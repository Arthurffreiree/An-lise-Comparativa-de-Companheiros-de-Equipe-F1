"""Persistência de telemetria guiada exclusivamente pelas push laps do processed."""

import hashlib
import logging
from collections import Counter
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path

import pandas as pd
from fastf1.core import Lap, Session

from f1_analysis.collection.manifest import record_attempt, utc_now
from f1_analysis.collection.session_collector import key_from_session, load_session
from f1_analysis.collection.telemetry_collector import raw_lap_telemetry
from f1_analysis.config.settings import Settings
from f1_analysis.processing.qualifying_laps import processed_qualifying_path
from f1_analysis.utils.paths import SessionKey, driver_identifier, telemetry_path
from f1_analysis.utils.storage import write_parquet

logger = logging.getLogger(__name__)


def available_push_telemetry_rounds(season: int, settings: Settings) -> list[int]:
    """Descubra somente processed de Q, sem calendário, coleta ou processamento."""
    root = settings.data_dir / "processed" / "laps" / f"season={season}"
    rounds = []
    for path in root.glob("round=*/Q/qualifying_laps.parquet"):
        value = path.parent.parent.name.removeprefix("round=")
        if value.isdecimal() and int(value) > 0 and str(int(value)) == value and path.is_file():
            rounds.append(int(value))
        else:
            logger.warning("Ignoring noncanonical processed partition: %s", path)
    return sorted(rounds)


def _integer(value: object, field: str, *, minimum: int = 1) -> int:
    """Aceite 12.0, mas recuse frações, booleanos, nulos e valores não finitos."""
    try:
        number = Decimal(str(value))
        if not number.is_finite() or number < minimum or number != number.to_integral_value():
            raise ValueError
        return int(number)
    except (InvalidOperation, ValueError, OverflowError) as exc:
        raise ValueError(f"Invalid {field}: {value!r}") from exc


def _identity(row: pd.Series) -> tuple[str | None, str | None, int]:
    abbreviation, number = row.get("Driver"), row.get("DriverNumber")
    driver = None
    if pd.notna(abbreviation) and str(abbreviation).strip():
        driver = driver_identifier(abbreviation)
        if not driver.isalpha():
            raise ValueError("Driver must be an abbreviation; use DriverNumber for numbers")
    driver_number = None
    if pd.notna(number) and str(number).strip():
        driver_number = driver_identifier(str(_integer(number, "DriverNumber", minimum=0)))
    if driver is None and driver_number is None:
        raise ValueError("Missing Driver and DriverNumber")
    return driver, driver_number, _integer(row["LapNumber"], "LapNumber")


def _identity_keys(item: dict) -> list[tuple[str, str, int]]:
    return [
        (field, item[field], item["LapNumber"])
        for field in ("DriverNumber", "Driver")
        if item.get(field) is not None and item.get("LapNumber") is not None
    ]


def _failure(summary: dict, item: dict | None, code: str, error: str) -> None:
    detail = {
        "season": summary["season"],
        "round": summary["round"],
        "session": "Q",
        "operation": "push_telemetry",
        "code": code,
        "error": error,
    }
    if item is not None:
        detail.update(
            driver=item.get("Driver"),
            driver_number=item.get("DriverNumber"),
            lap=item.get("LapNumber"),
            selection_row=item["selection_row"],
        )
        item["errors"].append(code)
    summary["failures"].append(detail)
    logger.warning("Push telemetry: %s", detail)


def _load_selection(path: Path, key: SessionKey, summary: dict) -> list[dict]:
    # Leia uma única versão para que o hash audite exatamente a seleção consumida.
    content = path.read_bytes()
    summary["selection_sha256"] = hashlib.sha256(content).hexdigest()
    laps = pd.read_parquet(BytesIO(content), engine="pyarrow")
    required = {"IsPushLap", "LapNumber", "QualifyingSegment"}
    if not laps.columns.is_unique or not required.issubset(laps.columns):
        raise ValueError(f"Processed requires unique columns including {sorted(required)}")
    if not {"Driver", "DriverNumber"}.intersection(laps.columns):
        raise ValueError("Processed requires DriverNumber or Driver")
    if not pd.api.types.is_bool_dtype(laps["IsPushLap"].dtype) or laps["IsPushLap"].isna().any():
        raise ValueError("IsPushLap must contain non-null booleans")
    for column in ("IsValidForAnalysis", "IsBasicValid", "IsAccurate"):
        if column not in laps:
            logger.warning("Processed has no %s; redundant check unavailable", column)
    # Inclua linhas não push na detecção: True/False para a mesma volta é contraditório.
    key_counts = Counter()
    selected = []
    for index, row in laps.reset_index(drop=True).iterrows():
        item = {
            "selection_row": index,
            "Season": key.season,
            "Round": key.round,
            "Session": key.session,
            "Driver": None,
            "DriverNumber": None,
            "LapNumber": None,
            "QualifyingSegment": row["QualifyingSegment"],
            "PushLapThreshold": row.get("PushLapThreshold"),
            "status": "failed",
            "action": "rejected",
            "errors": [],
        }
        identity_error = None
        try:
            item["Driver"], item["DriverNumber"], item["LapNumber"] = _identity(row)
            key_counts.update(_identity_keys(item))
        except (KeyError, TypeError, ValueError) as exc:
            identity_error = str(exc)
        if not row["IsPushLap"]:
            continue
        selected.append(item)
        if identity_error:
            _failure(summary, item, "invalid_selected_identity", identity_error)
            continue
        violated = [
            column
            for column in ("IsValidForAnalysis", "IsBasicValid", "IsAccurate")
            if column in laps
            and (not pd.api.types.is_bool(row[column]) or pd.isna(row[column]) or not row[column])
        ]
        if pd.isna(row["QualifyingSegment"]) or row["QualifyingSegment"] not in ("Q1", "Q2", "Q3"):
            violated.append("QualifyingSegment")
        for column, expected in (("Season", key.season), ("Round", key.round), ("Session", "Q")):
            if column in laps and (pd.isna(row[column]) or row[column] != expected):
                violated.append(column)
        if violated:
            _failure(summary, item, "invalid_push_invariants", f"Invalid fields: {violated}")
    for item in selected:
        if any(key_counts[value] > 1 for value in _identity_keys(item)):
            _failure(summary, item, "duplicate_selected_lap", "Duplicate identity in processed")
    thresholds = (
        laps.loc[laps["IsPushLap"], "PushLapThreshold"].dropna().unique().tolist()
        if "PushLapThreshold" in laps
        else []
    )
    summary["selection_threshold"] = thresholds[0] if len(thresholds) == 1 else thresholds or None
    summary["selected_laps"] = len(selected)
    summary["selected_drivers"] = len(
        {
            item["DriverNumber"] or item["Driver"]
            for item in selected
            if item["DriverNumber"] is not None or item["Driver"] is not None
        }
    )
    return selected


def _stream_status(data: pd.DataFrame) -> tuple[str, dict[str, int]]:
    """Complete significa presença de amostras dos dois streams, não qualidade científica."""
    if "DataStream" not in data or not data["DataStream"].isin(("car", "pos")).all():
        raise ValueError("Missing or invalid DataStream")
    streams = {name: int(data["DataStream"].eq(name).sum()) for name in ("car", "pos")}
    count = sum(value > 0 for value in streams.values())
    return ("complete" if count == 2 else "partial" if count == 1 else "failed"), streams


def _inspect_existing(path: Path, item: dict) -> None:
    data = pd.read_parquet(path, engine="pyarrow")
    for field in ("Season", "Round", "Session", "LapNumber"):
        if field not in data or not data[field].eq(item[field]).fillna(False).all():
            raise ValueError(f"Existing telemetry has inconsistent {field}")
    if item["Driver"] is not None:
        if "Driver" not in data or not data["Driver"].eq(item["Driver"]).fillna(False).all():
            raise ValueError("Existing telemetry has inconsistent Driver")
    if item["DriverNumber"] is not None:
        if "DriverNumber" in data:
            numbers = pd.to_numeric(data["DriverNumber"], errors="coerce")
            if not numbers.eq(int(item["DriverNumber"])).fillna(False).all():
                raise ValueError("Existing telemetry has inconsistent DriverNumber")
        elif item["Driver"] is None:
            if "Driver" not in data or not data["Driver"].eq(item["DriverNumber"]).all():
                raise ValueError("Cannot verify driver identity in existing telemetry")
    item["status"], item["streams"] = _stream_status(data)


def _match_lap(session: Session, item: dict) -> tuple[Lap | None, str | None]:
    laps = session.laps
    numbers = pd.to_numeric(laps["LapNumber"], errors="coerce")
    if item["DriverNumber"] is not None:
        drivers = pd.to_numeric(laps["DriverNumber"], errors="coerce")
        driver_mask = drivers.eq(int(item["DriverNumber"]))
    else:
        driver_mask = laps["Driver"].eq(item["Driver"])
    matches = laps.loc[driver_mask & numbers.eq(item["LapNumber"])]
    if len(matches) != 1:
        return None, "missing_selected_lap" if matches.empty else "ambiguous_selected_lap"
    lap = matches.iloc[0]
    driver, number, _ = _identity(lap)
    if item["Driver"] is not None and driver is not None and item["Driver"] != driver:
        return None, "inconsistent_selected_driver"
    item["Driver"] = item["Driver"] or driver
    item["DriverNumber"] = item["DriverNumber"] or number
    return lap, None


def collect_push_telemetry(
    season: int, round_number: int, *, force: bool = False, settings: Settings | None = None
) -> dict:
    """Consuma o processed; grave apenas telemetria selecionada e auditoria no manifesto.

    collected conta arquivos escritos; skipped conta arquivos reutilizados. available,
    partial e failed descrevem as voltas desta tentativa. Complete exige os dois
    streams. Arquivos antigos, inclusive parciais, só são regravados com force.
    """
    settings = settings or Settings()
    key = SessionKey(season, round_number, "Q")
    source = processed_qualifying_path(key, settings)
    summary = {
        "season": season,
        "round": round_number,
        "session": "Q",
        "event": round_number,
        "operation": "push_telemetry",
        "started_at": utc_now(),
        "force": force,
        "telemetry_requested": True,
        "status": "failed",
        "failures": [],
        "laps": [],
        "selection_path": str(source),
        "selection_sha256": None,
        "selection_threshold": None,
        "selected_laps": 0,
        "selected_drivers": 0,
        "already_available": 0,
        "collected": 0,
        "skipped": 0,
        "available": 0,
        "partial": 0,
        "failed": 0,
        "missing_selected_laps": 0,
        "ambiguous_selected_laps": 0,
    }
    load_failed = False
    try:
        logger.info("Loading push-lap selection: %s round %s", season, round_number)
        selected = summary["laps"] = _load_selection(source, key, summary)
        logger.info(
            "%s push laps selected; %s drivers represented",
            summary["selected_laps"],
            summary["selected_drivers"],
        )
        pending = []
        for item in selected:
            if item["errors"]:
                continue
            path = telemetry_path(
                key, item["Driver"] or item["DriverNumber"], item["LapNumber"], settings
            )
            item["path"] = str(path)
            if path.is_file() and not force:
                item["action"] = "skipped"
                try:
                    _inspect_existing(path, item)
                    if item["status"] != "complete":
                        _failure(
                            summary,
                            item,
                            "incomplete_existing_telemetry",
                            "Existing telemetry lacks streams; use --force to retry",
                        )
                except Exception as exc:
                    _failure(summary, item, "invalid_existing_telemetry", str(exc))
            else:
                item["action"] = "failed"
                pending.append(item)
        if not selected:
            logger.warning("No push laps selected for this event")
        if pending:
            try:
                logger.info(
                    "Loading FastF1 Q session with telemetry for %s pending laps", len(pending)
                )
                session = load_session(season, round_number, "Q", telemetry=True, settings=settings)
                if key_from_session(session) != key:
                    raise ValueError("Loaded session identity differs from the requested processed")
            except Exception as exc:
                load_failed = True
                for item in pending:
                    _failure(summary, item, "load_session", str(exc))
            else:
                matched = []
                for item in pending:
                    try:
                        lap, error = _match_lap(session, item)
                        if error:
                            _failure(summary, item, error, "Selected lap has no unambiguous match")
                        else:
                            matched.append((item, lap))
                    except Exception as exc:
                        _failure(summary, item, "match_selected_lap", str(exc))
                # Fallbacks podem revelar aliases duplicados só depois da carga.
                identities = Counter(value for item in selected for value in _identity_keys(item))
                for item, lap in matched:
                    if any(identities[value] > 1 for value in _identity_keys(item)):
                        _failure(
                            summary,
                            item,
                            "duplicate_selected_lap",
                            "Duplicate after driver resolution",
                        )
                        continue
                    try:
                        logger.info(
                            "Collecting %s lap %s (%s)",
                            item["Driver"] or item["DriverNumber"],
                            item["LapNumber"],
                            item["QualifyingSegment"],
                        )
                        data, failures = raw_lap_telemetry(lap)
                        for failure in failures:
                            _failure(summary, item, f"{failure['stream']}_stream", failure["error"])
                        if data.empty:
                            if not failures:
                                _failure(
                                    summary, item, "empty_telemetry", "Both streams unavailable"
                                )
                            continue
                        status, streams = _stream_status(data)
                        for field in (
                            "Season",
                            "Round",
                            "Session",
                            "Driver",
                            "DriverNumber",
                            "LapNumber",
                            "QualifyingSegment",
                            "PushLapThreshold",
                        ):
                            data[field] = item[field]
                        if write_parquet(data, Path(item["path"]), force=force):
                            item.update(action="collected", status=status, streams=streams)
                        else:
                            # Outro escritor criou o arquivo; nunca declare a extração como salva.
                            item["action"] = "skipped"
                            _inspect_existing(Path(item["path"]), item)
                            if item["status"] != "complete":
                                _failure(
                                    summary,
                                    item,
                                    "incomplete_existing_telemetry",
                                    "Use --force to retry",
                                )
                    except Exception as exc:
                        item["status"] = "failed"
                        _failure(summary, item, "collect_selected_lap", str(exc))
    except Exception as exc:
        _failure(summary, None, "load_selection", f"{type(exc).__name__}: {exc}")
    for item in summary["laps"]:
        summary["collected"] += int(item["action"] == "collected")
        summary["skipped"] += int(item["action"] == "skipped")
        summary["already_available"] += int(
            item["action"] == "skipped" and item["status"] == "complete"
        )
        summary["available"] += int(item["status"] == "complete")
        summary["partial"] += int(item["status"] == "partial")
        summary["failed"] += int(item["status"] == "failed")
    for name, code in (
        ("missing_selected_laps", "missing_selected_lap"),
        ("ambiguous_selected_laps", "ambiguous_selected_lap"),
    ):
        summary[name] = sum(failure["code"] == code for failure in summary["failures"])
    if load_failed:
        summary["status"] = "failed"
    elif summary["failures"]:
        summary["status"] = "partial" if summary["available"] or summary["partial"] else "failed"
    else:
        summary["status"] = "success" if summary["collected"] else "skipped"
    summary["finished_at"] = utc_now()
    logger.info(
        "Push telemetry summary: selected=%s collected=%s skipped=%s available=%s "
        "partial=%s failed=%s status=%s",
        summary["selected_laps"],
        summary["collected"],
        summary["skipped"],
        summary["available"],
        summary["partial"],
        summary["failed"],
        summary["status"],
    )
    # Falhas de auditoria não são suprimidas; nenhum processed/session/laps/circuit é regravado.
    record_attempt(settings, summary, key)
    return summary
