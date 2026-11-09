"""Episódios observados no car, com transições intervalares e censura explícita."""

import pandas as pd
import pyarrow as pa

from f1_analysis.processing.telemetry.temporal_validation import (
    CLOCK_EPSILON_SECONDS,
    Parameters,
    seconds,
)

IDENTITY_FIELDS = (
    "Season",
    "Round",
    "Session",
    "Driver",
    "DriverNumber",
    "LapNumber",
    "QualifyingSegment",
)
EVENT_FIELDS = [
    pa.field(name, pa.int64() if name in ("Season", "Round", "LapNumber") else pa.string())
    for name in IDENTITY_FIELDS
]
EVENT_FIELDS += [
    pa.field("EventNumber", pa.int64()),
    pa.field("TimeReference", pa.string()),
    pa.field("EventStatus", pa.string()),
    pa.field("EventLimitations", pa.string()),
    pa.field("FirstObservedBrakeCarRawRowIndex", pa.int64()),
    pa.field("LastObservedBrakeCarRawRowIndex", pa.int64()),
    pa.field("BrakeDurationMinSeconds", pa.float64()),
    pa.field("BrakeDurationMaxSeconds", pa.float64()),
    pa.field("BrakeEpisodeMaxCarSampleGapMs", pa.float64()),
]
for _edge in ("BrakeStart", "BrakeEnd"):
    for _bound in ("Earliest", "Latest"):
        for _clock in ("SessionTime", "LapTime"):
            EVENT_FIELDS.append(pa.field(f"{_edge}{_bound}{_clock}Seconds", pa.float64()))
    EVENT_FIELDS.append(pa.field(f"{_edge}CarSampleGapMs", pa.float64()))


def detect_braking_events(car: pd.DataFrame, clock: str, parameters: Parameters) -> list[dict]:
    """Não una pulsos. Não atravesse freio desconhecido, tempo ausente ou gap grande."""
    times, lap_times = seconds(car, clock), seconds(car, "Time")
    # O fallback existente pode usar Time; nunca rotule esse valor como SessionTime.
    session_times = seconds(car, "SessionTime") if clock == "SessionTime" else None
    duration_clock = "SessionTime" if clock == "SessionTime" else "LapTime"
    events = []
    active = None
    previous = None
    boundary = "start_of_stream"

    def transition(event: dict, edge: str, lower: tuple, upper: tuple) -> None:
        for name, sample in (("Earliest", lower), ("Latest", upper)):
            index, time, lap_time, _brake = sample
            event[f"{edge}{name}SessionTimeSeconds"] = (
                session_times.loc[index] if session_times is not None else None
            )
            event[f"{edge}{name}LapTimeSeconds"] = lap_time
        event[f"{edge}CarSampleGapMs"] = (upper[1] - lower[1]) * 1000

    def finish(reason: str | None = None) -> None:
        nonlocal active
        if active is None:
            return
        if reason:
            active["_limitations"].append(f"off:{reason}")
        complete = not active["_limitations"]
        active["EventStatus"] = "complete" if complete else "incomplete"
        active["EventLimitations"] = ";".join(active.pop("_limitations"))
        if complete:
            active["BrakeDurationMinSeconds"] = (
                active[f"BrakeEndEarliest{duration_clock}Seconds"]
                - active[f"BrakeStartLatest{duration_clock}Seconds"]
            )
            active["BrakeDurationMaxSeconds"] = (
                active[f"BrakeEndLatest{duration_clock}Seconds"]
                - active[f"BrakeStartEarliest{duration_clock}Seconds"]
            )
        active["EventNumber"] = len(events) + 1
        events.append(active)
        active = None

    for index, row in car.iterrows():
        time, lap_time, brake = times.loc[index], lap_times.loc[index], row.get("Brake")
        if pd.isna(time) or not pd.api.types.is_bool(brake):
            boundary = "missing_timestamp" if pd.isna(time) else "unknown_brake"
            finish(boundary)
            previous = None
            continue
        current = (index, time, lap_time, bool(brake))
        if previous and time - previous[1] > parameters.max_gap_seconds + CLOCK_EPSILON_SECONDS:
            boundary = "data_gap"
            finish(boundary)
            previous = None
        if brake:
            if active is None:
                active = {
                    "TimeReference": clock,
                    "FirstObservedBrakeCarRawRowIndex": index,
                    "BrakeEpisodeMaxCarSampleGapMs": None,
                    "_limitations": [],
                }
                if previous is not None:
                    transition(active, "BrakeStart", previous, current)
                else:
                    active["_limitations"].append(f"on:{boundary}")
            else:
                # Apenas pares True -> True dentro do fragmento observado.
                # As transições False -> True e True -> False têm gaps próprios.
                gap = (time - previous[1]) * 1000
                maximum = active["BrakeEpisodeMaxCarSampleGapMs"]
                active["BrakeEpisodeMaxCarSampleGapMs"] = (
                    gap if maximum is None else max(maximum, gap)
                )
            active["LastObservedBrakeCarRawRowIndex"] = index
        elif active is not None:
            transition(active, "BrakeEnd", previous, current)
            finish()
        previous = current
    finish("end_of_stream")
    return events
