"""Platôs mínimos e proeminência em segmentos originais, sem usar eventos ou anchors."""

import math
from dataclasses import asdict, dataclass

import pandas as pd
import pyarrow as pa

from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.car_quality import (
    CarQualityParameters,
    assess_car_quality,
    finite_number,
)
from f1_analysis.processing.telemetry.position_matching import POSITION_TYPE, match_positions
from f1_analysis.processing.telemetry.temporal_validation import (
    CLOCK_EPSILON_SECONDS,
    Parameters,
    _clock_evidence,
    seconds,
    validate_streams,
)

ALGORITHM_VERSION = "1"
SCHEMA_VERSION = "1"
EVENT_COLUMNS = {
    "braking": "BrakingEventNumbers",
    "throttle_reduction": "ThrottleReductionEventNumbers",
    "brake_throttle_overlap": "OverlapEventNumbers",
    "coasting": "CoastingEventNumbers",
    "throttle_recovery": "RecoveryEventNumbers",
}


@dataclass(frozen=True)
class MinimumParameters:
    min_prominence_kmh: float = 10.0
    max_gap_seconds: float = 1.0
    max_valid_speed_kmh: float = 400.0
    context_lookback_seconds: float = 3.0
    context_lookahead_seconds: float = 3.0
    freeze_min_samples: int = 5
    freeze_min_seconds: float = 1.0
    max_plausible_acceleration_ms2: float = 35.0
    max_plausible_deceleration_ms2: float = 100.0

    def __post_init__(self):
        if type(self.freeze_min_samples) is not int or self.freeze_min_samples < 2:
            raise ValueError("freeze_min_samples deve ser inteiro >= 2")
        for name, value in asdict(self).items():
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} deve ser finito e positivo")


def car_quality_parameters(parameters):
    """Parâmetros de qualidade car contidos nos parâmetros da 5.2."""
    return CarQualityParameters(
        **{name: getattr(parameters, name) for name in asdict(CarQualityParameters())}
    )


def list_type(item):
    return pa.list_(pa.field("element", item))


ANCHOR_TYPE = pa.struct(
    [
        pa.field("CornerNumber", pa.int64()),
        pa.field("CornerLetter", pa.string()),
        pa.field("AnchorSessionTimeSeconds", pa.float64()),
        pa.field("AnchorLapTimeSeconds", pa.float64()),
        pa.field("MappingStatus", pa.string()),
        pa.field("MarkerDistanceMeters", pa.float64()),
        pa.field("AnchorLimitations", list_type(pa.string())),
    ]
)
fields = [
    pa.field(n, pa.int64() if n in ("Season", "Round", "LapNumber") else pa.string())
    for n in IDENTITY_FIELDS
]
fields += [
    pa.field(n, pa.int64())
    for n in (
        "MinimumNumber",
        "SegmentNumber",
        "SegmentFirstCarRawRowIndex",
        "SegmentLastCarRawRowIndex",
        "PlateauSampleCount",
        "PreviousCarRawRowIndex",
        "NextCarRawRowIndex",
        "ProminenceLeftSearchStartCarRawRowIndex",
        "ProminenceRightSearchEndCarRawRowIndex",
    )
]
fields += [
    pa.field(n, pa.string())
    for n in (
        "TimeReference",
        "ProminenceClass",
        "MinimumStatus",
        "PositionWindowStatus",
        "AnchorContextStatus",
        "EventContextStatus",
    )
]
fields += [
    pa.field(n, pa.float64())
    for n in (
        "MinSpeedKmh",
        "PreviousCarGapMs",
        "NextCarGapMs",
        "ProminenceLeftKmh",
        "ProminenceRightKmh",
        "ProminenceKmh",
        "PositionWindowMaxGapMs",
    )
]
for prefix in ("PlateauStart", "PlateauEnd", "WindowStart", "WindowEnd"):
    fields += [
        pa.field(f"{prefix}{clock}Seconds", pa.float64()) for clock in ("SessionTime", "LapTime")
    ]
fields += [pa.field("PlateauCarRawRowIndices", list_type(pa.int64()))]
fields += [
    pa.field(f"Plateau{clock}Seconds", list_type(pa.float64()))
    for clock in ("SessionTime", "LapTime")
]
fields += [pa.field("MinSpeedPositions", list_type(POSITION_TYPE))]
for prefix in ("Previous", "Next"):
    fields += [pa.field(f"{prefix}{f.name}", f.type) for f in ANCHOR_TYPE]
fields += [pa.field("AnchorsWithinWindow", list_type(ANCHOR_TYPE))]
fields += [pa.field(n, list_type(pa.int64())) for n in EVENT_COLUMNS.values()]
fields += [
    pa.field(n, list_type(pa.string()))
    for n in (
        "MinimumLimitations",
        "PositionLimitations",
        "AnchorContextLimitations",
        "EventContextLimitations",
    )
]
MINIMUM_SCHEMA = pa.schema(fields, metadata={b"f1_analysis.speed_minima_schema_version": b"1"})


def _segments(car, parameters, quality):
    times = seconds(car, "SessionTime").tolist()
    speeds = car.get("Speed", pd.Series(None, index=car.index, dtype=object)).tolist()
    valid = [finite_number(v) and 0 <= v <= parameters.max_valid_speed_kmh for v in speeds]
    invalid = {
        idx
        for run in quality["constant_motion_runs"]
        if run["classification"] == "invalid"
        for idx in car.index
        if run["first_raw_row_index"] <= idx <= run["last_raw_row_index"]
    }
    jumps = {step["last_raw_row_index"] for step in quality["implausible_speed_steps"]}
    blocks, start, left = [], None, "lap_edge"
    for i in range(len(car)):
        reason = (
            "missing_timestamp"
            if pd.isna(times[i])
            else "invalid_speed"
            if not valid[i]
            else "frozen_car_channels"
            if car.index[i] in invalid
            else None
        )
        if reason:
            if start is not None:
                blocks.append((start, i - 1, left, reason))
            start, left = None, reason
            continue
        if (
            start is not None
            and times[i] - times[i - 1] > parameters.max_gap_seconds + CLOCK_EPSILON_SECONDS
        ):
            blocks.append((start, i - 1, left, "data_gap"))
            start, left = None, "data_gap"
        if start is not None and car.index[i] in jumps:
            blocks.append((start, i - 1, left, "implausible_speed_step"))
            start, left = None, "implausible_speed_step"
        if start is None:
            start = i
    if start is not None:
        blocks.append((start, len(car) - 1, left, "lap_edge"))
    return blocks, times, speeds, valid


def detect_minima(data: pd.DataFrame, parameters: MinimumParameters):
    temporal = Parameters(max_gap_seconds=parameters.max_gap_seconds)
    car, pos, audit = validate_streams(data, temporal)
    own_clock = _clock_evidence(car, car, "SessionTime")
    stats = audit["car"]["timestamps"]["SessionTime"]
    if (
        audit["time_reference"] != "SessionTime"
        or not stats["valid_type"]
        or stats["duplicates"]
        or stats["backwards"]
        or own_clock["contradictory"]
    ):
        audit["detection_status"] = "invalid_car_clock"
        return [], car, audit
    quality = assess_car_quality(
        car, car_quality_parameters(parameters), parameters.max_gap_seconds
    )
    blocks, times, speeds, valid = _segments(car, parameters, quality)
    audit.update(
        detection_status="available",
        segments=len(blocks),
        invalid_speed_samples=sum(not v for v in valid),
        car_quality=quality,
        single_plateau_segments_without_candidate=0,
        rejected_edge_plateaus=0,
    )
    lap_times = seconds(car, "Time").tolist()
    indices = car.index.tolist()
    minima = []
    for segment, (start, end, left_reason, right_reason) in enumerate(blocks, 1):
        a = start
        while a <= end:
            b = a
            while b < end and speeds[b + 1] == speeds[a]:
                b += 1
            edge = a == start or b == end
            left_higher = a > start and speeds[a - 1] > speeds[a]
            right_higher = b < end and speeds[b + 1] > speeds[a]
            is_valley = (
                (left_higher and right_higher)
                if not edge
                else (a == start and right_higher or b == end and left_higher)
            )
            if a == start and b == end:
                audit["single_plateau_segments_without_candidate"] += 1
            elif edge and not is_valley:
                audit["rejected_edge_plateaus"] += 1
            if not is_valley:
                a = b + 1
                continue
            v = speeds[a]
            limitations = ["segment_edge"] if edge else []
            if a == start:
                limitations.append(f"left:{left_reason}")
            if b == end:
                limitations.append(f"right:{right_reason}")
            prom, bounds = {}, {}
            for side, first, step in (("Left", a, -1), ("Right", b, 1)):
                j, peak = first + step, v
                if j < start or j > end:
                    prom[side], bounds[side] = None, None
                    continue
                while start <= j <= end and speeds[j] >= v:
                    peak = max(peak, speeds[j])
                    j += step
                bounds[side] = max(start, min(end, j - step))
                prom[side] = peak - v
                if j < start or j > end:
                    reason = left_reason if side == "Left" else right_reason
                    limitations.append(f"prominence_bounded:{side.lower()}:{reason}")
                    if (
                        not edge
                        and reason != "lap_edge"
                        and prom[side] < parameters.min_prominence_kmh
                    ):
                        limitations.append(f"unconfirmed:{side.lower()}:{reason}")
            previous, following = (a - 1 if a else None), (b + 1 if b + 1 < len(car) else None)
            lo, hi = (
                previous if previous is not None else a,
                following if following is not None else b,
            )
            gaps = {
                "Previous": (times[a] - times[previous]) * 1000 if previous is not None else None,
                "Next": (times[following] - times[b]) * 1000 if following is not None else None,
            }
            for label, gap in gaps.items():
                if (
                    gap is not None
                    and gap > (parameters.max_gap_seconds + CLOCK_EPSILON_SECONDS) * 1000
                ):
                    limitations.append(f"window_data_gap:{label.lower()}")
            if any(
                run["classification"] == "unconfirmed"
                and indices[lo] <= run["last_raw_row_index"]
                and indices[hi] >= run["first_raw_row_index"]
                for run in quality["constant_motion_runs"]
            ):
                limitations.append("constant_motion_channels")
            incomplete = edge or any(flag.startswith("unconfirmed:") for flag in limitations)
            observed_prom = [value for value in prom.values() if value is not None]
            prominence = min(observed_prom) if observed_prom else None
            row = dict(
                MinimumNumber=len(minima) + 1,
                SegmentNumber=segment,
                TimeReference="SessionTime",
                SegmentFirstCarRawRowIndex=indices[start],
                SegmentLastCarRawRowIndex=indices[end],
                MinSpeedKmh=v,
                PlateauSampleCount=b - a + 1,
                PlateauCarRawRowIndices=indices[a : b + 1],
                PlateauSessionTimeSeconds=times[a : b + 1],
                PlateauLapTimeSeconds=lap_times[a : b + 1],
                PreviousCarRawRowIndex=indices[previous] if previous is not None else None,
                NextCarRawRowIndex=indices[following] if following is not None else None,
                PreviousCarGapMs=gaps["Previous"],
                NextCarGapMs=gaps["Next"],
                ProminenceLeftKmh=prom["Left"],
                ProminenceRightKmh=prom["Right"],
                ProminenceKmh=prominence,
                ProminenceLeftSearchStartCarRawRowIndex=indices[bounds["Left"]]
                if bounds["Left"] is not None
                else None,
                ProminenceRightSearchEndCarRawRowIndex=indices[bounds["Right"]]
                if bounds["Right"] is not None
                else None,
                ProminenceClass=None
                if edge
                else "prominent"
                if prominence >= parameters.min_prominence_kmh
                else "weak",
                MinimumStatus="incomplete" if incomplete else "complete",
                MinimumLimitations=limitations,
            )
            for prefix, offset in (
                ("PlateauStart", a),
                ("PlateauEnd", b),
                ("WindowStart", lo),
                ("WindowEnd", hi),
            ):
                row[f"{prefix}SessionTimeSeconds"] = times[offset]
                row[f"{prefix}LapTimeSeconds"] = lap_times[offset]
            minima.append(row)
            a = b + 1
    # Adaptador de nomes: usa o matcher já existente, sem alterar seu comportamento.
    for row in minima:
        row["MinSpeedEarliestSessionTimeSeconds"] = row["WindowStartSessionTimeSeconds"]
        row["MinSpeedLatestSessionTimeSeconds"] = row["WindowEndSessionTimeSeconds"]
    match_positions(
        minima, pos, "SessionTime", audit["position_availability"], temporal, edges=("MinSpeed",)
    )
    for row in minima:
        row["PositionWindowStatus"] = row.pop("MinSpeedPositionWindowStatus")
        row["PositionWindowMaxGapMs"] = row.pop("MinSpeedPositionWindowMaxGapMs")
        row.pop("MinSpeedEarliestSessionTimeSeconds")
        row.pop("MinSpeedLatestSessionTimeSeconds")
        window = row["MinSpeedPositions"] or []
        repeated = any(
            all(a[axis] is not None and a[axis] == b[axis] for axis in ("X", "Y"))
            for a, b in zip(window, window[1:], strict=False)
        )
        row["PositionLimitations"] = ["repeated_coordinates"] if repeated else []
    return minima, car, audit
