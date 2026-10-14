"""Episódios observados no car, com transições intervalares e censura explícita."""

import pandas as pd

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
EVENT_SCHEMA = {
    **{name: "string" for name in IDENTITY_FIELDS},
    **{name: "Int64" for name in ("Season", "Round", "LapNumber", "EventNumber")},
    "TimeReference": "string",
    "EventStatus": "string",
    "EventLimitations": "string",
    "FirstObservedBrakeTimeSeconds": "float64",
    "LastObservedBrakeTimeSeconds": "float64",
    "FirstObservedBrakeLapTimeSeconds": "float64",
    "LastObservedBrakeLapTimeSeconds": "float64",
    "FirstObservedBrakeCarRawRowIndex": "Int64",
    "LastObservedBrakeCarRawRowIndex": "Int64",
    "BrakeDurationMinSeconds": "float64",
    "BrakeDurationMaxSeconds": "float64",
}
for _edge in ("BrakeOn", "BrakeOff"):
    for _bound in ("Lower", "Upper"):
        EVENT_SCHEMA[f"{_edge}{_bound}TimeSeconds"] = "float64"
        EVENT_SCHEMA[f"{_edge}{_bound}LapTimeSeconds"] = "float64"
        EVENT_SCHEMA[f"{_edge}{_bound}CarRawRowIndex"] = "Int64"
    EVENT_SCHEMA[f"{_edge}UncertaintySeconds"] = "float64"


def detect_braking_events(car: pd.DataFrame, clock: str, parameters: Parameters) -> list[dict]:
    """Não una pulsos. Não atravesse freio desconhecido, tempo ausente ou gap grande."""
    times, lap_times = seconds(car, clock), seconds(car, "Time")
    events = []
    active = None
    previous = None
    boundary = "start_of_stream"

    def transition(event: dict, edge: str, lower: tuple, upper: tuple) -> None:
        for name, sample in (("Lower", lower), ("Upper", upper)):
            index, time, lap_time, _brake = sample
            event[f"{edge}{name}TimeSeconds"] = time
            event[f"{edge}{name}LapTimeSeconds"] = lap_time
            event[f"{edge}{name}CarRawRowIndex"] = index
        event[f"{edge}UncertaintySeconds"] = upper[1] - lower[1]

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
                active["BrakeOffLowerTimeSeconds"] - active["BrakeOnUpperTimeSeconds"]
            )
            active["BrakeDurationMaxSeconds"] = (
                active["BrakeOffUpperTimeSeconds"] - active["BrakeOnLowerTimeSeconds"]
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
                    "FirstObservedBrakeTimeSeconds": time,
                    "FirstObservedBrakeLapTimeSeconds": lap_time,
                    "FirstObservedBrakeCarRawRowIndex": index,
                    "_limitations": [],
                }
                if previous is not None:
                    transition(active, "BrakeOn", previous, current)
                else:
                    active["_limitations"].append(f"on:{boundary}")
            active["LastObservedBrakeTimeSeconds"] = time
            active["LastObservedBrakeLapTimeSeconds"] = lap_time
            active["LastObservedBrakeCarRawRowIndex"] = index
        elif active is not None:
            transition(active, "BrakeOff", previous, current)
            finish()
        previous = current
    finish("end_of_stream")
    return events
