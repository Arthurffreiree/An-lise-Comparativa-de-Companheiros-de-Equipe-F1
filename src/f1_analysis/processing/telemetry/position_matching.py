"""Janelas com todas as posições observadas em torno de cada transição."""

import math
from bisect import bisect_left, bisect_right
from collections import Counter

import pandas as pd
import pyarrow as pa

from f1_analysis.processing.telemetry.temporal_validation import (
    CLOCK_EPSILON_SECONDS,
    Parameters,
    seconds,
)

POSITION_TYPE = pa.struct(
    [
        pa.field("Role", pa.string()),
        pa.field("RawRowIndex", pa.int64()),
        pa.field("SessionTimeSeconds", pa.float64()),
        pa.field("LapTimeSeconds", pa.float64()),
        pa.field("X", pa.float64()),
        pa.field("Y", pa.float64()),
        pa.field("Z", pa.float64()),
        pa.field("DeltaFromPreviousMs", pa.float64()),
        pa.field("Status", pa.string()),
    ]
)


def position_fields(edges: tuple[str, str]) -> list[pa.Field]:
    """Mesmo schema de janela para freio e acelerador."""
    return [
        field
        for edge in edges
        for field in (
            pa.field(f"{edge}Positions", pa.list_(POSITION_TYPE)),
            pa.field(f"{edge}PositionWindowStatus", pa.string()),
            pa.field(f"{edge}PositionWindowMaxGapMs", pa.float64()),
        )
    ]


POSITION_FIELDS = position_fields(("BrakeStart", "BrakeEnd"))


def _coordinate(value: object) -> float | None:
    if pd.api.types.is_number(value) and not pd.api.types.is_bool(value) and math.isfinite(value):
        return value
    return None


def match_positions(
    events: list[dict],
    pos: pd.DataFrame,
    clock: str,
    availability: str,
    parameters: Parameters,
    *,
    edges: tuple[str, str] = ("BrakeStart", "BrakeEnd"),
) -> None:
    """Before/after são estritos; inside inclui os dois limites. Nunca descarte inside.

    null significa janela indeterminável; [] significa transição delimitada,
    mas stream pos vazio. Defeitos de cobertura/coordenadas não removem amostras.
    """
    times = seconds(pos, clock).tolist()
    session_times, lap_times = seconds(pos, "SessionTime"), seconds(pos, "Time")
    clock_field = "SessionTime" if clock == "SessionTime" else "LapTime"

    for event in events:
        for edge in edges:
            status_field = f"{edge}PositionWindowStatus"
            event[f"{edge}Positions"] = None
            event[f"{edge}PositionWindowMaxGapMs"] = None
            lower, upper = (
                event.get(f"{edge}Earliest{clock_field}Seconds"),
                event.get(f"{edge}Latest{clock_field}Seconds"),
            )
            if lower is None or upper is None or pd.isna(lower) or pd.isna(upper):
                event[status_field] = "unobserved_transition"
                continue
            if pos.empty:
                event[f"{edge}Positions"] = []
                event[status_field] = "no_position_samples"
                continue
            if availability != "available":
                event[status_field] = availability
                continue

            # [left, right) contém TODAS as posições dentro do intervalo fechado.
            left, right = bisect_left(times, lower), bisect_right(times, upper)
            start, stop = max(0, left - 1), min(len(pos), right + 1)
            window = []
            for offset in range(start, stop):
                sample = pos.iloc[offset]
                time = times[offset]
                status = sample.get("Status")
                window.append(
                    {
                        "Role": "before" if time < lower else "after" if time > upper else "inside",
                        "RawRowIndex": int(sample.name),
                        "SessionTimeSeconds": session_times.loc[sample.name],
                        "LapTimeSeconds": lap_times.loc[sample.name],
                        **{axis: _coordinate(sample.get(axis)) for axis in ("X", "Y", "Z")},
                        "DeltaFromPreviousMs": (
                            (time - times[offset - 1]) * 1000 if offset > start else None
                        ),
                        "Status": status if isinstance(status, str) else None,
                    }
                )
            maximum = max((sample["DeltaFromPreviousMs"] for sample in window[1:]), default=None)
            # covered descreve somente presença das duas vizinhas externas.
            flags = ["covered" if left > 0 and right < len(pos) else "partial_coverage"]
            if (
                maximum is not None
                and maximum > (parameters.max_gap_seconds + CLOCK_EPSILON_SECONDS) * 1000
            ):
                flags.append("data_gap")
            if any(sample[axis] is None for sample in window for axis in ("X", "Y", "Z")):
                flags.append("invalid_coordinates")
            if any(not sample["Status"] or not sample["Status"].strip() for sample in window):
                flags.append("invalid_position_status")
            event[f"{edge}Positions"] = window
            event[f"{edge}PositionWindowMaxGapMs"] = maximum
            event[status_field] = ";".join(flags)


def position_quality(
    events: list[dict], *, edges: tuple[str, str] = ("BrakeStart", "BrakeEnd")
) -> dict:
    """Métricas de cobertura das janelas; nenhuma posição representativa/nearest."""
    statuses = Counter()
    gaps = []
    null_windows = empty_windows = inside_windows = samples = 0
    for event in events:
        for edge in edges:
            statuses[event[f"{edge}PositionWindowStatus"]] += 1
            window = event[f"{edge}Positions"]
            if window is None:
                null_windows += 1
                continue
            empty_windows += not window
            samples += len(window)
            inside_windows += any(sample["Role"] == "inside" for sample in window)
            if (gap := event[f"{edge}PositionWindowMaxGapMs"]) is not None:
                gaps.append(gap)
    observed = sum(statuses.values()) - statuses["unobserved_transition"]
    bracketed = sum(count for status, count in statuses.items() if status.startswith("covered"))
    return {
        "observed_transitions": observed,
        "position_window_status_counts": dict(statuses),
        "null_position_windows": null_windows,
        "empty_position_windows": empty_windows,
        "bracketed_position_windows": bracketed,
        "position_windows_with_inside_samples": inside_windows,
        "stored_position_samples": samples,
        "position_windows_with_data_gaps": sum(
            count for status, count in statuses.items() if "data_gap" in status.split(";")
        ),
        "median_position_window_max_gap_ms": pd.Series(gaps, dtype=float).median()
        if gaps
        else None,
        "max_position_window_gap_ms": max(gaps, default=None),
        "percent_observed_transitions_bracketed": 100 * bracketed / observed if observed else None,
    }
