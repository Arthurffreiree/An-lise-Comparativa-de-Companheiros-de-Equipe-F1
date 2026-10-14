"""Seleção e identidade locais compartilhadas; nenhuma dependência de FastF1."""

import hashlib
import logging
from collections import Counter
from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path

import pandas as pd

from f1_analysis.config.settings import Settings
from f1_analysis.utils.paths import SessionKey, driver_identifier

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


def load_push_selection(
    path: Path, key: SessionKey, summary: dict, report_failure: Callable
) -> list[dict]:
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
            report_failure(summary, item, "invalid_selected_identity", identity_error)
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
            report_failure(summary, item, "invalid_push_invariants", f"Invalid fields: {violated}")
    for item in selected:
        if any(key_counts[value] > 1 for value in _identity_keys(item)):
            report_failure(
                summary, item, "duplicate_selected_lap", "Duplicate identity in processed"
            )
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
