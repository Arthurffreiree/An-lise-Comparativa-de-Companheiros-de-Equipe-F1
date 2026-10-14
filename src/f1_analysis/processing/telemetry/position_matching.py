"""Associe transições já detectadas a posições observadas, sem extrapolação."""

import math
from bisect import bisect_left, bisect_right

import pandas as pd

from f1_analysis.processing.telemetry.temporal_validation import (
    CLOCK_EPSILON_SECONDS,
    Parameters,
    seconds,
)

POSITION_SCHEMA = {}
for _edge in ("BrakeOn", "BrakeOff"):
    POSITION_SCHEMA[f"{_edge}PositionMatchStatus"] = "string"
    POSITION_SCHEMA[f"{_edge}PositionTimeDeltaMs"] = "float64"
    for _side in ("", "Before", "After"):
        _prefix = f"{_edge}{_side}Position"
        POSITION_SCHEMA[f"{_prefix}RawRowIndex"] = "Int64"
        POSITION_SCHEMA[f"{_prefix}SampleTimeSeconds"] = "float64"
        POSITION_SCHEMA[f"{_prefix}Status"] = "string"
        for _axis in ("X", "Y", "Z"):
            POSITION_SCHEMA[f"{_prefix}{_axis}"] = "float64"


def _valid_coordinates(sample: pd.Series) -> bool:
    return all(
        pd.api.types.is_number(sample.get(axis))
        and not pd.api.types.is_bool(sample.get(axis))
        and math.isfinite(sample[axis])
        for axis in ("X", "Y", "Z")
    )


def match_positions(
    events: list[dict], pos: pd.DataFrame, clock: str, availability: str, parameters: Parameters
) -> None:
    times = seconds(pos, clock).tolist()

    def record(event: dict, prefix: str, offset: int) -> None:
        sample = pos.iloc[offset]
        event[f"{prefix}RawRowIndex"] = int(sample.name)
        event[f"{prefix}SampleTimeSeconds"] = times[offset]
        status = sample.get("Status")
        event[f"{prefix}Status"] = status if isinstance(status, str) else None
        if _valid_coordinates(sample):
            for axis in ("X", "Y", "Z"):
                event[f"{prefix}{axis}"] = sample[axis]

    for event in events:
        for edge in ("BrakeOn", "BrakeOff"):
            result = f"{edge}PositionMatchStatus"
            lower, upper = (
                event.get(f"{edge}LowerTimeSeconds"),
                event.get(f"{edge}UpperTimeSeconds"),
            )
            if lower is None or upper is None:
                event[result] = "unobserved_transition"
                continue
            if availability != "available":
                event[result] = availability
                continue
            # Vizinhas que delimitam TODO o intervalo, não apenas a amostra upper.
            before, after = bisect_right(times, lower) - 1, bisect_left(times, upper)
            if before >= 0:
                record(event, f"{edge}BeforePosition", before)
            if after < len(times):
                record(event, f"{edge}AfterPosition", after)
            if before < 0 or after == len(times):
                event[result] = "outside_position_coverage"
                continue
            covered = times[before : after + 1]
            if any(
                right - left > parameters.max_gap_seconds + CLOCK_EPSILON_SECONDS
                for left, right in zip(covered, covered[1:], strict=False)
            ):
                event[result] = "position_data_gap"
                continue
            if any(not _valid_coordinates(pos.iloc[i]) for i in range(before, after + 1)):
                event[result] = "invalid_position_coordinates"
                continue
            # Primeiro True/False observado = upper. Empate escolhe a amostra anterior.
            nearest = min(
                {max(0, after - 1), after},
                key=lambda i: (round(abs(times[i] - upper), 9), times[i]),
            )
            record(event, f"{edge}Position", nearest)
            delta = (times[nearest] - upper) * 1000
            event[f"{edge}PositionTimeDeltaMs"] = delta
            event[result] = (
                "matched_warning"
                if abs(delta) > parameters.position_warning_ms + CLOCK_EPSILON_SECONDS * 1000
                else "matched"
            )


def position_quality(events: list[dict]) -> dict:
    """Estatísticas absolutas; no Parquet, delta assinado = pos - car upper."""
    deltas = pd.Series(
        [
            abs(event[f"{edge}PositionTimeDeltaMs"])
            for event in events
            for edge in ("BrakeOn", "BrakeOff")
            if f"{edge}PositionTimeDeltaMs" in event
        ],
        dtype=float,
    )
    observed = sum(
        f"{edge}UpperTimeSeconds" in event for event in events for edge in ("BrakeOn", "BrakeOff")
    )
    return {
        "observed_transitions": observed,
        "matched_transitions": len(deltas),
        "median_position_time_delta_ms": deltas.median() if len(deltas) else None,
        "max_position_time_delta_ms": deltas.max() if len(deltas) else None,
        "percent_observed_transitions_matched": 100 * len(deltas) / observed if observed else None,
        "percent_observed_transitions_within_ms": {
            str(limit): 100 * int(deltas.le(limit + 0.001).sum()) / observed if observed else None
            for limit in (50, 100, 150, 250)
        },
    }
