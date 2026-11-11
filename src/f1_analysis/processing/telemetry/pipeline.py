"""Pipeline local com seleção compartilhada, auditoria por volta e hashes de entrada."""

import hashlib
import inspect
import json
import logging
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from f1_analysis.config.settings import Settings
from f1_analysis.processing.qualifying_laps import processed_qualifying_path
from f1_analysis.processing.telemetry.braking_events import (
    EVENT_FIELDS,
    IDENTITY_FIELDS,
    detect_braking_events,
)
from f1_analysis.processing.telemetry.car_quality import (
    CarQualityParameters,
    assess_car_quality,
    mark_event_quality,
)
from f1_analysis.processing.telemetry.position_matching import (
    POSITION_FIELDS,
    match_positions,
    position_quality,
)
from f1_analysis.processing.telemetry.temporal_validation import Parameters, validate_streams
from f1_analysis.utils.paths import SessionKey, telemetry_path
from f1_analysis.utils.push_selection import _identity, _identity_keys, load_push_selection
from f1_analysis.utils.storage import atomic_target, json_value, read_json, write_json

logger = logging.getLogger(__name__)
ALGORITHM_VERSION = "3"
SCHEMA_VERSION = "2"
EVENT_SCHEMA = pa.schema(
    EVENT_FIELDS + POSITION_FIELDS,
    metadata={b"f1_analysis.event_schema_version": SCHEMA_VERSION.encode("ascii")},
)


def _selection_failure(summary: dict, item: dict, code: str, error: str) -> None:
    item["errors"].append(code)
    summary["failures"].append(
        {"selection_row": item["selection_row"], "code": code, "error": error}
    )


def _read_telemetry(item: dict, key: SessionKey, settings: Settings) -> tuple[dict, bytes | None]:
    """Abreviação é o caminho preferido; sem ela, resolva número apenas nos raw locais.

    Um único alias é aceito. Todos os candidatos examinados participam do hash,
    inclusive arquivos incompatíveis/ilegíveis; não se escolhe o primeiro match.
    """
    if item["Driver"]:
        paths = [telemetry_path(key, item["Driver"], item["LapNumber"], settings)]
    else:
        root = settings.raw_data_dir / "telemetry" / key.partition / "Q"
        paths = sorted(root.glob(f"*/lap={item['LapNumber']}.parquet"))
    inputs, matches = [], []
    for path in paths:
        entry = {"path": path.relative_to(settings.project_root).as_posix(), "sha256": None}
        try:
            content = path.read_bytes()
            entry["sha256"] = hashlib.sha256(content).hexdigest()
            if item["Driver"]:
                matches.append(content)
            else:
                data = pd.read_parquet(BytesIO(content), engine="pyarrow")
                if "DriverNumber" in data and not data.empty:
                    numbers = pd.to_numeric(data["DriverNumber"], errors="coerce")
                    if numbers.eq(int(item["DriverNumber"])).fillna(False).all():
                        matches.append(content)
        except (OSError, ValueError) as exc:
            entry["error"] = str(exc)
        inputs.append(entry)
    return {"selection_row": item["selection_row"], "files": inputs, "matches": len(matches)}, (
        matches[0] if len(matches) == 1 else None
    )


def _verify_identity(data: pd.DataFrame, item: dict) -> dict:
    for field in ("Season", "Round", "Session", "LapNumber"):
        if field not in data or data.empty or not data[field].eq(item[field]).fillna(False).all():
            raise ValueError(f"Raw incompatível: {field}")
    identity = {field: item[field] for field in IDENTITY_FIELDS}
    resolved = set()
    for _, row in (
        data[[field for field in ("Driver", "DriverNumber", "LapNumber") if field in data]]
        .drop_duplicates()
        .iterrows()
    ):
        driver, number, lap = _identity(row)
        for field, value in (("Driver", driver), ("DriverNumber", number)):
            if value is not None and item[field] is not None and value != item[field]:
                raise ValueError(f"Identidade raw diverge da seleção: {field}")
        if item["Driver"] is not None and driver != item["Driver"]:
            raise ValueError("Raw sem Driver da seleção")
        if (
            item["DriverNumber"] is not None
            and "DriverNumber" in data
            and number != item["DriverNumber"]
        ):
            raise ValueError("Raw com DriverNumber ausente ou incompatível")
        if item["Driver"] is None and number != item["DriverNumber"]:
            raise ValueError("Raw sem DriverNumber da seleção")
        resolved.add((driver or item["Driver"], number or item["DriverNumber"], lap))
    if len(resolved) != 1:
        raise ValueError("Identidade ambígua no raw")
    identity["Driver"], identity["DriverNumber"], _ = resolved.pop()
    return identity


def process_telemetry_events(
    season: int,
    round_number: int,
    *,
    force: bool = False,
    settings: Settings | None = None,
    parameters: Parameters | None = None,
    quality_parameters: CarQualityParameters | None = None,
) -> dict:
    settings, parameters = settings or Settings(), parameters or Parameters()
    quality_parameters = quality_parameters or CarQualityParameters()
    key = SessionKey(season, round_number, "Q")
    source = processed_qualifying_path(key, settings)
    folder = settings.data_dir / "processed" / "events" / key.partition / "Q"
    output, metadata_path = folder / "braking_events.parquet", folder / "processing.json"
    summary = {"season": season, "round": round_number, "session": "Q", "failures": []}
    selected = load_push_selection(source, key, summary, _selection_failure)
    inputs, contents = [], {}
    for item in selected:
        if item["errors"]:
            continue
        provenance, content = _read_telemetry(item, key, settings)
        inputs.append(provenance)
        contents[item["selection_row"]] = content
    provenance = {
        "algorithm_version": ALGORITHM_VERSION,
        "schema_version": SCHEMA_VERSION,
        "parameters": asdict(parameters),
        "car_quality_parameters": asdict(quality_parameters),
        "car_quality_implementation_sha256": hashlib.sha256(
            Path(inspect.getfile(assess_car_quality)).read_bytes()
        ).hexdigest(),
        "selection_path": source.relative_to(settings.project_root).as_posix(),
        "selection_sha256": summary["selection_sha256"],
        "telemetry_inputs": inputs,
    }
    fingerprint = hashlib.sha256(
        json.dumps(provenance, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    if not force and output.is_file() and metadata_path.is_file():
        try:
            previous = read_json(metadata_path)
            if (
                isinstance(previous, dict)
                and previous.get("input_fingerprint") == fingerprint
                and previous.get("output_sha256") == hashlib.sha256(output.read_bytes()).hexdigest()
            ):
                logger.info("Events unchanged: season=%s round=%s; skipped", season, round_number)
                return {**previous, "action": "skipped"}
        except (OSError, ValueError):
            logger.warning("Unreadable previous output metadata; regenerating %s", folder)

    # Resolva identidades antes de detectar eventos, recusando aliases duplicados.
    prepared, audits = [], []
    for item in selected:
        audit = {
            **{field: item[field] for field in IDENTITY_FIELDS},
            "selection_row": item["selection_row"],
            "status": "failed",
            "errors": list(item["errors"]),
            **{
                name: None
                for name in (
                    "car_samples",
                    "pos_samples",
                    "car_duplicate_timestamps",
                    "pos_duplicate_timestamps",
                    "car_missing_timestamps",
                    "pos_missing_timestamps",
                )
            },
            "braking_events_detected": 0,
            "incomplete_braking_events": 0,
            **position_quality([]),
        }
        audits.append(audit)
        if item["errors"]:
            continue
        try:
            content = contents[item["selection_row"]]
            if content is None:
                raise ValueError("Telemetria ausente, ilegível ou com múltiplos aliases locais")
            data = pd.read_parquet(BytesIO(content), engine="pyarrow")
            identity = _verify_identity(data, item)
            car, pos, validation = validate_streams(data, parameters)
            audit.update(identity)
            audit.update(validation)
            if validation["time_reference"] is None or car.empty or "Brake" not in car:
                raise ValueError("Car sem relógio ordenado utilizável ou canal Brake")
            prepared.append((identity, car, pos, audit))
        except Exception as exc:
            audit["errors"].append(str(exc))
            logger.warning(
                "Telemetry rejected %s lap %s: %s", item["Driver"], item["LapNumber"], exc
            )

    counts = Counter(value for identity, *_ in prepared for value in _identity_keys(identity))
    all_events = []
    for identity, car, pos, audit in prepared:
        if any(counts[value] > 1 for value in _identity_keys(identity)):
            audit["errors"].append("duplicate_resolved_identity")
            continue
        clock = audit["time_reference"]
        events = detect_braking_events(car, clock, parameters)
        audit["car_quality"] = assess_car_quality(
            car, quality_parameters, parameters.max_gap_seconds
        )
        audit["quality_marking_issues"] = mark_event_quality(
            events, car, audit["car_quality"], "braking"
        )
        match_positions(events, pos, clock, audit["position_availability"], parameters)
        for event in events:
            event.update(identity)
        all_events.extend(events)
        audit.update(position_quality(events))
        audit["braking_events_detected"] = len(events)
        audit["incomplete_braking_events"] = sum(e["EventStatus"] == "incomplete" for e in events)
        issues = []
        for stream in ("car", "pos"):
            if audit[stream]["missing_columns"] or any(
                values["missing"] or values["invalid_nonmissing"]
                for values in audit[stream]["channels"].values()
            ):
                issues.append(f"{stream}_channel_quality")
            stats = audit[stream]["timestamps"][clock]
            if stats["missing"] or stats["large_gaps"]:
                issues.append(f"{stream}_timestamp_gaps")
            for field, time_stats in audit[stream]["timestamps"].items():
                if (
                    not time_stats["valid_type"]
                    or time_stats["missing"]
                    or time_stats["duplicates"]
                    or time_stats["backwards"]
                ):
                    issues.append(f"{stream}_{field}_quality")
        if audit["position_availability"] != "available":
            issues.append(audit["position_availability"])
        if audit["incomplete_braking_events"]:
            issues.append("incomplete_events")
        if any(
            e[f"{edge}PositionWindowStatus"] != "covered"
            for e in events
            for edge in ("BrakeStart", "BrakeEnd")
        ):
            issues.append("position_window_limitations")
        audit["warnings"] = issues
        audit["status"] = "partial" if issues else "success"

    # Schema explícito inclusive para datasets vazios, listas vazias e listas nulas.
    # Não deixe o pandas inferir object/string para as estruturas aninhadas.
    table = pa.Table.from_pylist(json_value(all_events), schema=EVENT_SCHEMA)
    statuses = Counter(audit["status"] for audit in audits)
    status = (
        "failed"
        if audits and statuses["failed"] == len(audits)
        else "partial"
        if statuses["failed"] or statuses["partial"]
        else "success"
    )
    summary.update(
        **provenance,
        input_fingerprint=fingerprint,
        generated_at=datetime.now(UTC).isoformat(),
        status=status,
        action="written",
        force=force,
        quality_policy=(
            "Detecção inalterada; apenas tokens. frozen_car_channels e throttle_above_100 "
            "excluem o evento de métricas; constant_motion_channels é informativo. "
            "Borda externa desconhecida inclui a vizinha car adjacente."
        ),
        event_rows=table.num_rows,
        event_columns=table.num_columns,
        laps=audits,
        lap_status_counts=dict(statuses),
        position_quality=position_quality(all_events),
        time_units="session/lap timestamps in seconds; car/position sample gaps in milliseconds",
        coordinate_units="original raw X/Y/Z units; no conversion or distance calculation",
        continuity_policy=(
            "Split car at gaps > max_gap_seconds; flag position gaps, retaining samples"
        ),
        position_window_policy=(
            "Last pos strictly before earliest, all pos inside the closed interval, "
            "first pos strictly after latest; no nearest representative. "
            "Null list: undeterminable window. Empty list: observed transition without pos samples."
        ),
        car_gap_policy=(
            "Episode maximum uses only consecutive True samples within the observed fragment; "
            "excludes start/end transition gaps and gaps that split fragments. "
            "Null when fewer than two True samples were observed."
        ),
        time_reference_policy=(
            "TimeReference identifies the validated clock used for detection, durations and gaps. "
            "On fallback to Time, unusable car SessionTime bounds stay null; "
            "never relabel lap time."
        ),
        deprecated_parameters={
            "position_warning_ms": (
                "Accepted and fingerprinted for CLI compatibility; unused by windows"
            )
        },
        sampling_limitation=(
            "Intervals assume no unobserved brake toggles between adjacent samples. "
            "Shorter pulses and motion between position samples remain unobserved."
        ),
    )
    # O JSON é o recibo da versão exata do Parquet. Uma interrupção entre escritas
    # deixa hashes divergentes e obriga regeneração na execução seguinte.
    with atomic_target(output) as temporary:
        pq.write_table(table, temporary)
    summary["output_sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
    write_json(summary, metadata_path, force=True)
    logger.info(
        "Events season=%s round=%s status=%s laps=%s events=%s",
        season,
        round_number,
        status,
        dict(statuses),
        table.num_rows,
    )
    return json_value(summary)
