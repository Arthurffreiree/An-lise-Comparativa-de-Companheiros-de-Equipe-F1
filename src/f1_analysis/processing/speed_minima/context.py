"""Contexto temporal descritivo de artefatos locais com proveniência conferida."""

import hashlib
import json
from io import BytesIO

import pyarrow.parquet as pq

from f1_analysis.processing.speed_minima.detection import EVENT_COLUMNS
from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.car_quality import event_interval, finite_number
from f1_analysis.processing.telemetry.temporal_validation import CLOCK_EPSILON_SECONDS


def load_context_source(
    path, receipt_path, selection_sha, inputs, expected_versions, root, kind, quality=None
):
    """Ausência/staleness torna só este contexto indisponível; nunca impede os vales.

    Para eventos, `quality` exige os mesmos parâmetros e a mesma implementação de
    qualidade car usados pela 5.2; divergência torna o contexto stale.
    """
    provenance = {
        "path": path.relative_to(root).as_posix(),
        "receipt_path": receipt_path.relative_to(root).as_posix(),
        "sha256": None,
        "receipt_sha256": None,
    }
    blobs = {}
    for name, source in (("data", path), ("receipt", receipt_path)):
        try:
            blobs[name] = source.read_bytes()
            provenance["sha256" if name == "data" else "receipt_sha256"] = hashlib.sha256(
                blobs[name]
            ).hexdigest()
        except OSError as exc:
            provenance[f"{name}_error"] = str(exc)
    try:
        metadata = json.loads(blobs["receipt"])
        current = {f["path"]: f["sha256"] for item in inputs for f in item["files"]}
        previous = {
            f["path"]: f["sha256"] for item in metadata["telemetry_inputs"] for f in item["files"]
        }
        if (
            metadata["selection_sha256"] != selection_sha
            or current != previous
            or metadata["output_sha256"] != provenance["sha256"]
            or (metadata["algorithm_version"], metadata["schema_version"]) != expected_versions
            or metadata["status"] not in ("success", "partial")
        ):
            raise ValueError("Proveniência incompatível com seleção, telemetrias, saída ou versões")
        if quality is not None and (
            metadata.get("car_quality_parameters") != quality["parameters"]
            or metadata.get("car_quality_implementation_sha256") != quality["implementation_sha256"]
        ):
            raise ValueError(
                "Qualidade car do contexto difere da 5.2 (parâmetros ou implementação)"
            )
        if kind == "anchors":
            source = (root / metadata["circuit_path"]).resolve()
            if not source.is_relative_to(root.resolve()):
                raise ValueError("Circuito fora da raiz")
            provenance["current_circuit_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
            if provenance["current_circuit_sha256"] != metadata["circuit_sha256"]:
                raise ValueError("Circuito alterado desde o mapeamento")
        table = pq.ParquetFile(BytesIO(blobs["data"])).read()
        required = set(IDENTITY_FIELDS) | (
            {
                "CornerNumber",
                "CornerLetter",
                "PositionSessionTimeSeconds",
                "PositionLapTimeSeconds",
                "MappingStatus",
                "MarkerDistanceMeters",
                "MappingLimitations",
            }
            if kind == "anchors"
            else {"EventNumber", "TimeReference", "EventStatus", "EventLimitations"}
        )
        if kind == "throttle":
            required.add("EventType")
        if kind != "anchors":
            edges = ("BrakeStart", "BrakeEnd") if kind == "braking" else ("EventStart", "EventEnd")
            required.update(
                f"{edge}{bound}SessionTimeSeconds"
                for edge in edges
                for bound in ("Earliest", "Latest")
            )
        if not required.issubset(table.column_names):
            raise ValueError("Schema de contexto incompleto")
        provenance["status"] = "available"
        return provenance, {"rows": table.to_pylist(), "laps": metadata["laps"]}
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as exc:
        provenance.update(status="unavailable_or_stale", reason=str(exc))
        return provenance, None


def lap_context(source, identity):
    if source is None:
        return None

    def same(row):
        return all(row.get(field) == identity[field] for field in IDENTITY_FIELDS)

    audits = [row for row in source["laps"] if same(row)]
    if not audits or any(row.get("errors") or row.get("status") == "failed" for row in audits):
        return None
    return [row for row in source["rows"] if same(row)]


def anchor_record(row):
    return {
        "CornerNumber": row["CornerNumber"],
        "CornerLetter": row["CornerLetter"],
        "AnchorSessionTimeSeconds": row["PositionSessionTimeSeconds"],
        "AnchorLapTimeSeconds": row["PositionLapTimeSeconds"],
        "MappingStatus": row["MappingStatus"],
        "MarkerDistanceMeters": row["MarkerDistanceMeters"],
        "AnchorLimitations": row["MappingLimitations"],
    }


def add_context(minima, car, identity, sources, validation, parameters):
    local = {kind: lap_context(source, identity) for kind, source in sources.items()}
    audit = {"ignored_anchors": 0, "event_interval_issues": []}
    invalid_runs = [
        run
        for run in validation.get("car_quality", {}).get("constant_motion_runs", [])
        if run["classification"] == "invalid"
    ]

    def frozen_anchor(anchor):
        return any(
            run["start_session_seconds"]
            <= anchor["PositionSessionTimeSeconds"]
            <= run["end_session_seconds"]
            for run in invalid_runs
        )

    anchors = local["anchors"]
    anchor_reason = None
    if anchors is not None:
        audit["ignored_anchors"] = sum(
            not finite_number(r["PositionSessionTimeSeconds"]) for r in anchors
        )
        anchors = [r for r in anchors if finite_number(r["PositionSessionTimeSeconds"])]
        if any(
            a["PositionSessionTimeSeconds"] > b["PositionSessionTimeSeconds"]
            for a, b in zip(anchors, anchors[1:], strict=False)
        ):
            anchors, anchor_reason = None, "unordered_anchors"
        if validation["position_availability"] != "available":
            anchors, anchor_reason = None, "unverified_position_clock"
    event_data = {}
    for kind, column in EVENT_COLUMNS.items():
        source_kind = "braking" if kind == "braking" else "throttle"
        rows = local[source_kind]
        event_data[column] = None if rows is None else []
        if rows is None:
            continue
        for event in rows:
            if kind != "braking" and event["EventType"] != kind:
                continue
            interval, issue = event_interval(event, kind, car)
            if issue:
                audit["event_interval_issues"].append(
                    {"source": source_kind, "event_number": event["EventNumber"], "reason": issue}
                )
            if interval is not None:
                event_data[column].append((event["EventNumber"], interval, issue))
    for row in minima:
        lo, hi = row["WindowStartSessionTimeSeconds"], row["WindowEndSessionTimeSeconds"]
        known_window = finite_number(lo) and finite_number(hi) and lo <= hi
        row["AnchorContextLimitations"] = []
        row["AnchorsWithinWindow"] = None
        row["AnchorContextStatus"] = (
            "available" if anchors is not None and known_window else "unavailable"
        )
        if anchors is None or not known_window:
            row["AnchorContextLimitations"].append(
                anchor_reason
                or ("undetermined_window" if not known_window else "anchors_unavailable_or_stale")
            )
        else:
            before = [r for r in anchors if r["PositionSessionTimeSeconds"] < lo]
            after = [r for r in anchors if r["PositionSessionTimeSeconds"] > hi]
            inside = [r for r in anchors if lo <= r["PositionSessionTimeSeconds"] <= hi]
            row["AnchorsWithinWindow"] = [anchor_record(r) for r in inside]
            if inside:
                row["AnchorContextLimitations"].append("anchor_within_window")
            if any(frozen_anchor(anchor) for anchor in inside):
                row["AnchorContextLimitations"].append("anchor_during_frozen_car_data:within")
            if audit["ignored_anchors"]:
                row["AnchorContextLimitations"].append("anchors_without_observation_ignored")
            for prefix, values, chosen in (
                ("Previous", before, before[-1] if before else None),
                ("Next", after, after[0] if after else None),
            ):
                if chosen is None:
                    row["AnchorContextLimitations"].append(f"no_{prefix.lower()}_anchor")
                else:
                    row.update({f"{prefix}{k}": v for k, v in anchor_record(chosen).items()})
                    if frozen_anchor(chosen):
                        row["AnchorContextLimitations"].append(
                            f"anchor_during_frozen_car_data:{prefix.lower()}"
                        )
                    if (
                        sum(
                            r["PositionSessionTimeSeconds"] == chosen["PositionSessionTimeSeconds"]
                            for r in values
                        )
                        > 1
                    ):
                        row["AnchorContextLimitations"].append(f"{prefix.lower()}_anchor_time_tie")
        limits = []
        if local["braking"] is None:
            limits.append("braking_unavailable_or_stale")
        if local["throttle"] is None:
            limits.append("throttle_unavailable_or_stale")
        if not known_window:
            limits.append("undetermined_window")
        if any(
            issue["reason"] != "observed_interval_fallback"
            for issue in audit["event_interval_issues"]
        ):
            limits.append("unlinkable_events_in_lap")
        row["EventContextLimitations"] = limits
        available = sum(local[k] is not None for k in ("braking", "throttle"))
        for kind, column in EVENT_COLUMNS.items():
            events = event_data[column]
            if events is None or not known_window:
                row[column] = None
                continue
            if kind in ("braking", "throttle_reduction"):
                left, right = (
                    lo - parameters.context_lookback_seconds,
                    row["PlateauEndSessionTimeSeconds"],
                )
            elif kind == "throttle_recovery":
                left, right = (
                    lo,
                    row["PlateauEndSessionTimeSeconds"] + parameters.context_lookahead_seconds,
                )
            else:
                left, right = lo, hi
            linked = [
                (number, issue)
                for number, (a, b), issue in events
                if a <= right + CLOCK_EPSILON_SECONDS and b >= left - CLOCK_EPSILON_SECONDS
            ]
            row[column] = [number for number, _ in linked]
            if any(issue == "observed_interval_fallback" for _, issue in linked):
                if "linked_event_interval_fallback" not in limits:
                    limits.append("linked_event_interval_fallback")
        row["EventContextStatus"] = (
            "unavailable"
            if not available or not known_window
            else "partial"
            if limits
            else "available"
        )
    return audit
