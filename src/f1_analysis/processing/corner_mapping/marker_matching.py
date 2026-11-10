"""Candidatos geométricos e correspondência ordenada, sem reconstruir trajetórias."""

import math
from collections import Counter
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
import pyarrow as pa

from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.position_matching import POSITION_TYPE, _coordinate
from f1_analysis.processing.telemetry.temporal_validation import (
    CLOCK_EPSILON_SECONDS,
    Parameters,
    _clock_evidence,
    _stream,
    seconds,
)
from f1_analysis.utils.push_selection import _integer

ALGORITHM_VERSION = "1"
SCHEMA_VERSION = "1"
# FastF1 3.9.2: core.Telemetry e _api.position_data; documentado desde 2020.
RAW_UNITS_PER_METER = 10.0
ANCHOR_POSITION_TYPE = pa.struct([*POSITION_TYPE, pa.field("Date", pa.string())])
CANDIDATE_TYPE = pa.struct(
    [
        pa.field("RawRowIndex", pa.int64()),
        pa.field("SessionTimeSeconds", pa.float64()),
        pa.field("LapTimeSeconds", pa.float64()),
        pa.field("MarkerDistanceMeters", pa.float64()),
        pa.field("OrderedCostIncreaseMeters", pa.float64()),
    ]
)
ANCHOR_SCHEMA = pa.schema(
    [
        pa.field(n, pa.int64() if n in ("Season", "Round", "LapNumber") else pa.string())
        for n in IDENTITY_FIELDS
    ]
    + [
        pa.field("SelectionRow", pa.int64()),
        pa.field("MarkerRowIndex", pa.int64()),
        pa.field("CornerOrder", pa.int64()),
        pa.field("CornerNumber", pa.int64()),
        pa.field("CornerLetter", pa.string()),
        pa.field("MarkerX", pa.float64()),
        pa.field("MarkerY", pa.float64()),
        pa.field("PositionRawRowIndex", pa.int64()),
        pa.field("PositionSessionTimeSeconds", pa.float64()),
        pa.field("PositionLapTimeSeconds", pa.float64()),
        pa.field("MarkerDistanceMeters", pa.float64()),
        pa.field("UnconstrainedPositionRawRowIndex", pa.int64()),
        pa.field("UnconstrainedMarkerDistanceMeters", pa.float64()),
        pa.field("CandidateCount", pa.int64()),
        pa.field("PlausibleCandidateCount", pa.int64()),
        pa.field("CandidatePositions", pa.list_(pa.field("element", CANDIDATE_TYPE))),
        pa.field("AnchorPositions", pa.list_(pa.field("element", ANCHOR_POSITION_TYPE))),
        pa.field("AnchorMaxGapMs", pa.float64()),
        pa.field("MappingStatus", pa.string()),
        pa.field("MappingLimitations", pa.list_(pa.field("element", pa.string()))),
    ],
    metadata={b"f1_analysis.corner_schema_version": SCHEMA_VERSION.encode()},
)


@dataclass(frozen=True)
class MappingParameters:
    candidate_count: int = 5
    candidate_band_meters: float = 10.0
    ambiguity_delta_meters: float = 2.0
    distance_warning_meters: float = 25.0
    max_gap_seconds: float = 1.0

    def __post_init__(self) -> None:
        if type(self.candidate_count) is not int or self.candidate_count < 1:
            raise ValueError("candidate_count deve ser inteiro positivo")
        for name, value in asdict(self).items():
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} deve ser finito e positivo")


def prepare_markers(circuit: pd.DataFrame) -> tuple[list[dict], dict]:
    """Ordem nominal Number/Letter; linha original identifica inclusive inválidos."""
    if not circuit.columns.is_unique or circuit.empty:
        raise ValueError("Circuito vazio ou com colunas duplicadas")
    markers = []
    for index, row in circuit.reset_index(drop=True).iterrows():
        issues = []
        try:
            number = _integer(row.get("Number"), "Number")
        except ValueError:
            number = None
            issues.append("invalid_marker_number")
        letter = row.get("Letter")
        if letter is None or pd.isna(letter):
            letter = ""
        if not isinstance(letter, str) or (letter and not letter.isalpha()):
            letter = str(letter)
            issues.append("invalid_marker_letter")
        x, y = _coordinate(row.get("X")), _coordinate(row.get("Y"))
        if x is None or y is None:
            issues.append("invalid_marker_coordinates")
        markers.append(
            dict(
                MarkerRowIndex=index,
                CornerNumber=number,
                CornerLetter=letter,
                MarkerX=x,
                MarkerY=y,
                CornerOrder=None,
                MappingLimitations=issues,
            )
        )
    identities = Counter((m["CornerNumber"], m["CornerLetter"]) for m in markers)
    for marker in markers:
        if identities[marker["CornerNumber"], marker["CornerLetter"]] > 1:
            marker["MappingLimitations"].append("duplicate_marker_identity")
    ordered = sorted(
        (m for m in markers if not m["MappingLimitations"]),
        key=lambda m: (m["CornerNumber"], m["CornerLetter"]),
    )
    for order, marker in enumerate(ordered, 1):
        marker["CornerOrder"] = order
    return markers, {
        "marker_count": len(markers),
        "invalid_markers": sum(bool(m["MappingLimitations"]) for m in markers),
        "nominal_order": [m["MarkerRowIndex"] for m in ordered],
        "source_rows_reordered": [m["MarkerRowIndex"] for m in ordered]
        != sorted(m["MarkerRowIndex"] for m in ordered),
        "missing_columns": sorted({"Number", "Letter", "X", "Y"} - set(circuit.columns)),
    }


def prepare_positions(data: pd.DataFrame, parameters: MappingParameters):
    """Audite só pos. Não ordene/deduplique; vizinhas continuam no stream inteiro."""
    if not data.columns.is_unique or "DataStream" not in data:
        raise ValueError("Telemetria exige colunas únicas e DataStream")
    raw = data.reset_index(drop=True)
    pos = raw.loc[raw["DataStream"].eq("pos")].copy()
    audit = _stream(pos, "pos", Parameters(max_gap_seconds=parameters.max_gap_seconds))
    # Mesma validação de origens, agora interna ao único stream consumido.
    audit["clock_evidence"] = _clock_evidence(pos, pos, "SessionTime")
    audit["unknown_stream_rows"] = int((~raw["DataStream"].isin(("car", "pos"))).sum())
    times, lap_times = seconds(pos, "SessionTime"), seconds(pos, "Time")
    reasons = {int(index): [] for index in pos.index}
    for name, values in (("SessionTime", times), ("Time", lap_times)):
        duplicate = values.notna() & values.duplicated(keep=False)
        for index in pos.index:
            if pd.isna(values.loc[index]):
                reasons[int(index)].append(f"missing_or_invalid_{name}")
            if duplicate.loc[index]:
                reasons[int(index)].append(f"duplicate_{name}")
    for index, row in pos.iterrows():
        if any(_coordinate(row.get(axis)) is None for axis in ("X", "Y")):
            reasons[int(index)].append("invalid_xy")
        status = row.get("Status")
        if not isinstance(status, str) or status != "OnTrack":
            reasons[int(index)].append("not_on_track_or_unknown_status")
    fatal = []
    if audit["timestamps"]["SessionTime"]["backwards"]:
        fatal.append("backwards_session_time")
    if audit["clock_evidence"]["contradictory"]:
        fatal.append("contradictory_position_clocks")
    eligible = [index for index in pos.index if not reasons[int(index)]] if not fatal else []
    audit.update(
        time_reference="SessionTime",
        fatal_limitations=fatal,
        eligible_samples=len(eligible),
        excluded_samples=len(pos) - len(eligible),
        excluded_rows=[{"raw_row_index": i, "reasons": r} for i, r in reasons.items() if r],
        exclusion_counts=dict(Counter(reason for r in reasons.values() for reason in r)),
    )
    known = times.dropna()
    audit["large_gap_intervals"] = [
        {
            "before_raw_row_index": int(known.index[i - 1]),
            "after_raw_row_index": int(known.index[i]),
            "gap_ms": (known.iloc[i] - known.iloc[i - 1]) * 1000,
        }
        for i in range(1, len(known))
        if known.iloc[i] - known.iloc[i - 1] > parameters.max_gap_seconds + CLOCK_EPSILON_SECONDS
    ]
    return pos, eligible, audit


def empty_rows(markers: list[dict], reason: str) -> list[dict]:
    return [
        {
            **marker,
            "MappingLimitations": [*marker["MappingLimitations"], reason],
            "MappingStatus": "insufficient_data",
            "CandidateCount": 0,
            "PlausibleCandidateCount": 0,
            "CandidatePositions": [],
            "AnchorPositions": None,
        }
        for marker in markers
    ]


def _ordered_path(nodes: list[dict]) -> tuple[list[int], dict[int, float]]:
    """DAG: máxima cobertura, menor soma de distâncias, desempate pelos índices.

    Arestas admitem índice igual. Saltos não têm penalidade artificial em metros.
    Forward/backward calcula o melhor custo condicionado a cada candidato;
    alternativas só são comparadas quando têm a mesma cobertura ótima.
    """
    if not nodes:
        return [], {}
    forward, backward = [], {}
    for i, node in enumerate(nodes):
        options = [(0, 0.0, ())]
        options += [
            forward[j]
            for j in range(i)
            if (nodes[j]["order"] < node["order"] and nodes[j]["index"] <= node["index"])
        ]
        count, cost, path = min(options)
        forward.append((count - 1, cost + node["distance"], (*path, i)))
    best_count, best_cost, chosen = min(forward)
    for i in reversed(range(len(nodes))):
        node = nodes[i]
        options = [(0, 0.0)]
        options += [
            backward[j]
            for j in range(i + 1, len(nodes))
            if (nodes[j]["order"] > node["order"] and nodes[j]["index"] >= node["index"])
        ]
        count, cost = min(options)
        backward[i] = (count - 1, cost + node["distance"])
    increases = {}
    for i, node in enumerate(nodes):
        count = forward[i][0] + backward[i][0] + 1
        if count == best_count:
            increases[i] = max(0.0, forward[i][1] + backward[i][1] - node["distance"] - best_cost)
    return list(chosen), increases


def _neighbors(pos: pd.DataFrame, anchor_index: int, parameters: MappingParameters):
    offset = pos.index.get_loc(anchor_index)
    start, stop = max(0, offset - 1), min(len(pos), offset + 2)
    times, lap_times = seconds(pos, "SessionTime"), seconds(pos, "Time")
    samples, issues = [], []
    for i in range(start, stop):
        sample = pos.iloc[i]
        index, date = sample.name, sample.get("Date")
        samples.append(
            {
                "Role": "before" if i < offset else "after" if i > offset else "anchor",
                "RawRowIndex": int(index),
                "SessionTimeSeconds": times.loc[index],
                "LapTimeSeconds": lap_times.loc[index],
                **{axis: _coordinate(sample.get(axis)) for axis in ("X", "Y", "Z")},
                "Status": sample.get("Status") if isinstance(sample.get("Status"), str) else None,
                "Date": date.isoformat()
                if isinstance(date, pd.Timestamp) and pd.notna(date)
                else None,
                "DeltaFromPreviousMs": (times.iloc[i] - times.iloc[i - 1]) * 1000
                if i > start
                else None,
            }
        )
    gaps = [s["DeltaFromPreviousMs"] for s in samples[1:] if pd.notna(s["DeltaFromPreviousMs"])]
    maximum = max(gaps, default=None)
    if len(samples) != 3:
        issues.append("missing_neighbor")
    if any(pd.isna(s["SessionTimeSeconds"]) or pd.isna(s["LapTimeSeconds"]) for s in samples):
        issues.append("invalid_neighbor_time")
    if any(s[axis] is None for s in samples for axis in ("X", "Y")):
        issues.append("invalid_neighbor_xy")
    if any(s["Status"] != "OnTrack" for s in samples):
        issues.append("neighbor_not_on_track")
    if any(g <= 0 for g in gaps):
        issues.append("nonpositive_neighbor_gap")
    if (
        maximum is not None
        and maximum > (parameters.max_gap_seconds + CLOCK_EPSILON_SECONDS) * 1000
    ):
        issues.append("anchor_data_gap")
    return samples, maximum, issues


def match_markers(data: pd.DataFrame, markers: list[dict], parameters: MappingParameters):
    pos, eligible, audit = prepare_positions(data, parameters)
    rows = empty_rows(markers, "no_eligible_positions")
    if not eligible:
        for row in rows:
            row["MappingLimitations"].extend(audit["fatal_limitations"])
        return rows, audit
    times, lap_times = seconds(pos, "SessionTime"), seconds(pos, "Time")
    xy = pos.loc[eligible, ["X", "Y"]].to_numpy(dtype=float)
    nodes = []
    for marker in sorted(markers, key=lambda m: m["CornerOrder"] or math.inf):
        row = rows[marker["MarkerRowIndex"]]
        row["MappingLimitations"] = list(marker["MappingLimitations"])
        if marker["MappingLimitations"]:
            continue
        distances = np.hypot(xy[:, 0] - marker["MarkerX"], xy[:, 1] - marker["MarkerY"])
        distances /= RAW_UNITS_PER_METER
        ranking = sorted(
            (i for i in range(len(eligible)) if np.isfinite(distances[i])),
            key=lambda i: (distances[i], eligible[i]),
        )
        if not ranking:
            row["MappingStatus"] = "unmapped"
            row["MappingLimitations"].append("nonfinite_geometric_distances")
            continue
        closest = ranking[0]
        row.update(
            UnconstrainedPositionRawRowIndex=int(eligible[closest]),
            UnconstrainedMarkerDistanceMeters=float(distances[closest]),
        )
        near = [
            i
            for i in ranking
            if distances[i] <= distances[closest] + parameters.candidate_band_meters
        ]
        if len(near) > parameters.candidate_count:
            row["MappingLimitations"].append("candidate_pool_limited")
        for i in sorted(near[: parameters.candidate_count], key=lambda i: eligible[i]):
            nodes.append(
                dict(
                    marker=marker["MarkerRowIndex"],
                    order=marker["CornerOrder"],
                    index=int(eligible[i]),
                    distance=float(distances[i]),
                )
            )
        row["MappingStatus"] = "unmapped"
    chosen, increases = _ordered_path(nodes)
    chosen_by_marker = {nodes[i]["marker"]: i for i in chosen}
    shared = Counter(nodes[i]["index"] for i in chosen)
    ordered_rows = sorted(
        (r for r in rows if r.get("UnconstrainedPositionRawRowIndex") is not None),
        key=lambda r: r["CornerOrder"],
    )
    inversions = []
    for left, right in zip(ordered_rows, ordered_rows[1:], strict=False):
        if left["UnconstrainedPositionRawRowIndex"] > right["UnconstrainedPositionRawRowIndex"]:
            inversions.append([left["MarkerRowIndex"], right["MarkerRowIndex"]])
            for row in (left, right):
                row["MappingLimitations"].append("unconstrained_order_inversion")
    for row in rows:
        candidates = [(i, n) for i, n in enumerate(nodes) if n["marker"] == row["MarkerRowIndex"]]
        row["CandidatePositions"] = [
            dict(
                RawRowIndex=n["index"],
                SessionTimeSeconds=times.loc[n["index"]],
                LapTimeSeconds=lap_times.loc[n["index"]],
                MarkerDistanceMeters=n["distance"],
                OrderedCostIncreaseMeters=increases.get(i),
            )
            for i, n in candidates
        ]
        row["CandidateCount"] = len(candidates)
        plausible = sum(
            increases.get(i, math.inf) <= parameters.ambiguity_delta_meters + 1e-9
            for i, _ in candidates
        )
        row["PlausibleCandidateCount"] = plausible
        selected = chosen_by_marker.get(row["MarkerRowIndex"])
        if selected is None:
            if candidates:
                row["MappingLimitations"].append("no_ordered_assignment")
            continue
        node = nodes[selected]
        window, gap, local_issues = _neighbors(pos, node["index"], parameters)
        ambiguity = list(local_issues)
        if plausible > 1:
            ambiguity.append("multiple_ordered_candidates")
        if shared[node["index"]] > 1:
            ambiguity.append("shared_position_sample")
        if node["distance"] > parameters.distance_warning_meters:
            ambiguity.append("distant_observed_anchor")
        if node["index"] != row["UnconstrainedPositionRawRowIndex"]:
            row["MappingLimitations"].append("ordered_choice_differs_from_nearest")
        row["MappingLimitations"].extend(ambiguity)
        row.update(
            PositionRawRowIndex=node["index"],
            PositionSessionTimeSeconds=times.loc[node["index"]],
            PositionLapTimeSeconds=lap_times.loc[node["index"]],
            MarkerDistanceMeters=node["distance"],
            AnchorPositions=window,
            AnchorMaxGapMs=gap,
            MappingStatus="ambiguous" if ambiguity else "mapped",
        )
    audit.update(
        unconstrained_inversions=inversions,
        assigned_markers=len(chosen),
        shared_anchor_rows=sum(shared[nodes[i]["index"]] > 1 for i in chosen),
    )
    return rows, audit
