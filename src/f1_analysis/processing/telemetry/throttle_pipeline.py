"""Processamento local de acelerador; entradas e resultados de freio são somente leitura."""

import hashlib
import inspect
import json
import logging
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from f1_analysis.config.settings import Settings
from f1_analysis.processing.qualifying_laps import processed_qualifying_path
from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.car_quality import (
    CarQualityParameters,
    assess_car_quality,
    mark_event_quality,
)
from f1_analysis.processing.telemetry.pipeline import (
    ALGORITHM_VERSION as BRAKING_ALGORITHM_VERSION,
)
from f1_analysis.processing.telemetry.pipeline import (
    SCHEMA_VERSION as BRAKING_SCHEMA_VERSION,
)
from f1_analysis.processing.telemetry.pipeline import (
    _read_telemetry,
    _selection_failure,
    _verify_identity,
)
from f1_analysis.processing.telemetry.position_matching import match_positions, position_quality
from f1_analysis.processing.telemetry.temporal_validation import (
    Parameters,
    seconds,
    validate_streams,
)
from f1_analysis.processing.telemetry.throttle_events import (
    ALGORITHM_VERSION,
    EDGES,
    SCHEMA_VERSION,
    THROTTLE_SCHEMA,
    ThrottleParameters,
    detect_throttle_events,
    throttle_quality,
)
from f1_analysis.utils.paths import SessionKey
from f1_analysis.utils.push_selection import _identity_keys, load_push_selection
from f1_analysis.utils.storage import atomic_target, json_value, read_json, write_json

logger = logging.getLogger(__name__)


def _braking_source(
    folder, selection_sha: str, inputs: list[dict]
) -> tuple[dict, pd.DataFrame | None]:
    provenance, contents = {}, {}
    for name in ("braking_events.parquet", "processing.json"):
        try:
            contents[name] = (folder / name).read_bytes()
            provenance[name] = hashlib.sha256(contents[name]).hexdigest()
        except OSError:
            provenance[name] = None
    try:
        metadata = json.loads(contents["processing.json"])
        current_raw = {f["path"]: f["sha256"] for source in inputs for f in source["files"]}
        braking_raw = {
            f["path"]: f["sha256"]
            for source in metadata["telemetry_inputs"]
            for f in source["files"]
        }
        if (
            metadata["output_sha256"] != provenance["braking_events.parquet"]
            or metadata["selection_sha256"] != selection_sha
            or metadata["algorithm_version"] != BRAKING_ALGORITHM_VERSION
            or metadata.get("schema_version") != BRAKING_SCHEMA_VERSION
            or current_raw != braking_raw
        ):
            raise ValueError("Braking events não correspondem às entradas/versões atuais")
        columns = [
            *IDENTITY_FIELDS,
            "EventNumber",
            "TimeReference",
            "FirstObservedBrakeCarRawRowIndex",
            "LastObservedBrakeCarRawRowIndex",
        ]
        braking = (
            pq.ParquetFile(BytesIO(contents["braking_events.parquet"]))
            .read(columns=columns)
            .to_pandas()
        )
        if not set(columns).issubset(braking.columns):
            raise ValueError("Schema de braking events insuficiente")
        provenance["status"] = "available"
        return provenance, braking
    except (KeyError, ValueError, OSError, TypeError) as exc:
        provenance.update(status="unavailable_or_stale", reason=str(exc))
        return provenance, None


def _associate_braking(
    events: list[dict], braking: pd.DataFrame | None, identity: dict, car: pd.DataFrame, clock: str
) -> None:
    candidates = braking
    if candidates is not None:
        for field in IDENTITY_FIELDS:
            if identity[field] is not None:
                candidates = candidates.loc[candidates[field].eq(identity[field])]
        candidates = candidates.loc[candidates.TimeReference.eq(clock)]
    times = seconds(car, clock)
    for event in events:
        if event["EventType"] != "brake_throttle_overlap":
            continue
        if candidates is None:
            event["BrakingAssociationStatus"] = "braking_unavailable_or_stale"
            continue
        first = times.loc[event["FirstObservedCarRawRowIndex"]]
        last = times.loc[event["LastObservedCarRawRowIndex"]]
        matches = []
        for _, row in candidates.iterrows():
            start_index, end_index = (
                row.FirstObservedBrakeCarRawRowIndex,
                row.LastObservedBrakeCarRawRowIndex,
            )
            if start_index not in times or end_index not in times:
                continue
            lower, upper = times.loc[start_index], times.loc[end_index]
            if pd.notna(lower) and pd.notna(upper) and lower <= last and upper >= first:
                matches.append((int(row.EventNumber), lower <= first and last <= upper))
        if len(matches) == 1 and matches[0][1]:
            event["RelatedBrakeEventNumber"] = matches[0][0]
            event["BrakingAssociationStatus"] = "matched"
        else:
            event["BrakingAssociationStatus"] = (
                "ambiguous"
                if len(matches) > 1
                else "partial_temporal_overlap"
                if matches
                else "no_match"
            )


def _totals(audits: list[dict]) -> dict:
    scalar = (
        "car_samples",
        "pos_samples",
        "valid_throttle_samples",
        "missing_throttle_samples",
        "invalid_type_throttle_samples",
        "out_of_range_throttle_samples",
        "overlap_samples",
        "overlap_operational_samples",
        "incomplete_events",
        "single_sample_events",
        "time_to_full_throttle_available",
        "incomplete_recoveries",
        "full_returns_without_time_to_full",
        "events_with_position_limitations",
    )
    result = {name: sum(audit.get(name, 0) or 0 for audit in audits) for name in scalar}
    for name in (
        "event_counts",
        "recovery_outcomes",
        "full_throttle_statuses",
        "overlap_band_counts",
        "out_of_range_throttle_values",
        "braking_association_counts",
    ):
        counter = Counter()
        for audit in audits:
            counter.update(audit.get(name, {}))
        result[name] = dict(counter)
    denominator = result["overlap_samples"]
    result["overlap_band_percentages"] = {
        band: 100 * count / denominator if denominator else None
        for band, count in result["overlap_band_counts"].items()
    }
    result["car_large_gaps"] = sum(
        audit.get("car", {})
        .get("timestamps", {})
        .get(audit.get("time_reference"), {})
        .get("large_gaps", 0)
        for audit in audits
    )
    return result


def process_throttle_events(
    season: int,
    round_number: int,
    *,
    force: bool = False,
    settings: Settings | None = None,
    parameters: ThrottleParameters | None = None,
    quality_parameters: CarQualityParameters | None = None,
) -> dict:
    settings, parameters = settings or Settings(), parameters or ThrottleParameters()
    quality_parameters = quality_parameters or CarQualityParameters()
    temporal_parameters = Parameters(max_gap_seconds=parameters.max_gap_seconds)
    key = SessionKey(season, round_number, "Q")
    source = processed_qualifying_path(key, settings)
    folder = settings.data_dir / "processed" / "events" / key.partition / "Q"
    output, report_path = folder / "throttle_events.parquet", folder / "throttle_processing.json"
    summary = {"season": season, "round": round_number, "session": "Q", "failures": []}
    selected = load_push_selection(source, key, summary, _selection_failure)
    inputs, contents = [], {}
    for item in selected:
        if not item["errors"]:
            record, content = _read_telemetry(item, key, settings)
            inputs.append(record)
            contents[item["selection_row"]] = content
    braking_provenance, braking = _braking_source(folder, summary["selection_sha256"], inputs)
    provenance = {
        "algorithm_version": ALGORITHM_VERSION,
        "schema_version": SCHEMA_VERSION,
        "position_schema_version": BRAKING_SCHEMA_VERSION,
        "parameters": asdict(parameters),
        "car_quality_parameters": asdict(quality_parameters),
        "car_quality_implementation_sha256": hashlib.sha256(
            Path(inspect.getfile(assess_car_quality)).read_bytes()
        ).hexdigest(),
        "selection_sha256": summary["selection_sha256"],
        "selection_path": source.relative_to(settings.project_root).as_posix(),
        "telemetry_inputs": inputs,
        "braking_input": braking_provenance,
    }
    fingerprint = hashlib.sha256(
        json.dumps(provenance, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    if not force and output.is_file() and report_path.is_file():
        try:
            previous = read_json(report_path)
            if (
                previous.get("input_fingerprint") == fingerprint
                and previous.get("output_sha256") == hashlib.sha256(output.read_bytes()).hexdigest()
            ):
                logger.info("Throttle unchanged: season=%s round=%s; skipped", season, round_number)
                return {**previous, "action": "skipped"}
        except (OSError, ValueError, AttributeError):
            logger.warning("Invalid previous throttle receipt; regenerating %s", folder)
    prepared, audits = [], []
    for item in selected:
        audit = {
            **{field: item[field] for field in IDENTITY_FIELDS},
            "selection_row": item["selection_row"],
            "status": "failed",
            "errors": list(item["errors"]),
        }
        audits.append(audit)
        if item["errors"]:
            continue
        try:
            content = contents[item["selection_row"]]
            if content is None:
                raise ValueError("Telemetria ausente, ilegível ou ambígua")
            data = pd.read_parquet(BytesIO(content), engine="pyarrow")
            identity = _verify_identity(data, item)
            car, pos, validation = validate_streams(data, temporal_parameters)
            audit.update(identity)
            audit.update(validation)
            audit.update(throttle_quality(car, [], parameters))
            if audit["time_reference"] is None or not audit["valid_throttle_samples"]:
                raise ValueError("Car sem relógio válido ou sem amostras válidas de Throttle")
            prepared.append((identity, car, pos, audit))
        except Exception as exc:
            audit["errors"].append(str(exc))
            logger.warning(
                "Throttle rejected %s lap %s: %s", item["Driver"], item["LapNumber"], exc
            )
    counts = Counter(value for identity, *_ in prepared for value in _identity_keys(identity))
    all_events = []
    for identity, car, pos, audit in prepared:
        if any(counts[value] > 1 for value in _identity_keys(identity)):
            audit["errors"].append("duplicate_resolved_identity")
            continue
        try:
            clock = audit["time_reference"]
            events = detect_throttle_events(car, clock, parameters)
            audit["car_quality"] = assess_car_quality(
                car, quality_parameters, parameters.max_gap_seconds
            )
            audit["quality_marking_issues"] = mark_event_quality(
                events, car, audit["car_quality"], "throttle"
            )
            _associate_braking(events, braking, identity, car, clock)
            match_positions(
                events, pos, clock, audit["position_availability"], temporal_parameters, edges=EDGES
            )
            for event in events:
                event.update(identity)
            audit.update(throttle_quality(car, events, parameters))
            audit["position_quality"] = position_quality(events, edges=EDGES)
            audit["events_with_position_limitations"] = sum(
                any(e[f"{edge}PositionWindowStatus"] != "covered" for edge in EDGES) for e in events
            )
            audit["braking_association_counts"] = dict(
                Counter(
                    e["BrakingAssociationStatus"]
                    for e in events
                    if e["EventType"] == "brake_throttle_overlap"
                )
            )
            issues = []
            for name in (
                "missing_throttle_samples",
                "invalid_type_throttle_samples",
                "out_of_range_throttle_samples",
                "incomplete_events",
                "single_sample_events",
            ):
                if audit[name]:
                    issues.append(name)
            for stream in ("car", "pos"):
                if audit[stream]["missing_columns"] or any(
                    v["missing"] or v["invalid_nonmissing"]
                    for v in audit[stream]["channels"].values()
                ):
                    issues.append(f"{stream}_channel_quality")
                if any(
                    s["missing"]
                    or s["duplicates"]
                    or s["backwards"]
                    or s["large_gaps"]
                    or not s["valid_type"]
                    for s in audit[stream]["timestamps"].values()
                ):
                    issues.append(f"{stream}_timestamp_quality")
            if audit["position_availability"] != "available" or any(
                e[f"{edge}PositionWindowStatus"] != "covered" for e in events for edge in EDGES
            ):
                issues.append("position_window_limitations")
            if any(
                e["BrakingAssociationStatus"] not in ("matched", "not_applicable") for e in events
            ):
                issues.append("braking_association_limitations")
            audit.update(warnings=issues, status="partial" if issues else "success")
            all_events.extend(events)
        except Exception as exc:
            audit["errors"].append(str(exc))
            logger.exception(
                "Throttle detection failed %s lap %s", identity["Driver"], identity["LapNumber"]
            )
    table = pa.Table.from_pylist(json_value(all_events), schema=THROTTLE_SCHEMA)
    statuses = Counter(a["status"] for a in audits)
    drivers = defaultdict(list)
    for audit in audits:
        drivers[audit["Driver"] or audit["DriverNumber"] or "UNKNOWN"].append(audit)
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
        lap_status_counts=dict(statuses),
        laps=audits,
        session_quality=_totals(audits),
        drivers={driver: _totals(laps) for driver, laps in drivers.items()},
        position_quality=position_quality(all_events, edges=EDGES),
        methodology={
            "throttle_range": (
                "Only finite numeric 0..100; no clipping. Invalid samples split sequences."
            ),
            "movement": (
                "Retrospective cumulative reversals from latest tied extrema; independent of Brake."
            ),
            "confirmation": (
                "DetectionConfirmedCarRawRowIndex is when minimum amplitude becomes observable."
            ),
            "initial_partial_throttle": (
                "A movement anchored at a partial first sample of a block has unknown start. "
                "Only departure from the valid-range endpoints 0/100 is delimited there."
            ),
            "full_throttle": (
                "First upward crossing; 2+ consecutive observations confirm samples, "
                "not continuous control."
            ),
            "time_to_full": (
                "max(0, full earliest - reapply latest), full latest - reapply earliest; "
                "only same recovery."
            ),
            "overlap": (
                "Brake True and valid Throttle > 0. Operational: strictly above overlap_throttle. "
                "No intention inferred."
            ),
            "overlap_means": (
                "Arithmetic statistics of observed samples, not time-weighted averages."
            ),
            "coasting": "Candidate: Brake False and valid Throttle <= near_zero_throttle.",
            "positions": (
                "Shared original before/inside/after windows. "
                "No interpolation or integrated Distance."
            ),
            "braking_link": (
                "Same lap identity and validated clock; "
                "unique containing observed braking interval only."
            ),
        },
    )
    with atomic_target(output) as temporary:
        pq.write_table(table, temporary)
    summary["output_sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
    write_json(summary, report_path, force=True)
    logger.info(
        "Throttle season=%s round=%s status=%s laps=%s events=%s types=%s",
        season,
        round_number,
        status,
        dict(statuses),
        table.num_rows,
        summary["session_quality"]["event_counts"],
    )
    return json_value(summary)
