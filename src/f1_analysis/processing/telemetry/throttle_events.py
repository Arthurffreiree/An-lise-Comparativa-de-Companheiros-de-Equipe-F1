"""Movimentos retrospectivos de throttle e condições observadas dos dois pedais."""

import math
from collections import Counter
from dataclasses import asdict, dataclass

import pandas as pd
import pyarrow as pa

from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.position_matching import position_fields
from f1_analysis.processing.telemetry.temporal_validation import CLOCK_EPSILON_SECONDS, seconds

ALGORITHM_VERSION = "1"
SCHEMA_VERSION = "1"
EDGES = ("EventStart", "EventEnd")
EVENT_TYPES = ("throttle_reduction", "throttle_recovery", "brake_throttle_overlap", "coasting")


@dataclass(frozen=True)
class ThrottleParameters:
    near_zero_throttle: float = 2.0
    full_throttle: float = 95.0
    minimum_reduction: float = 10.0
    minimum_reapplication: float = 10.0
    overlap_throttle: float = 10.0
    max_gap_seconds: float = 1.0

    def __post_init__(self) -> None:
        if any(not math.isfinite(value) for value in asdict(self).values()):
            raise ValueError("Todos os parâmetros devem ser finitos")
        if not 0 <= self.near_zero_throttle <= self.overlap_throttle < self.full_throttle <= 100:
            raise ValueError("Exige 0 <= near-zero <= overlap < full-throttle <= 100")
        if not all(0 < v <= 100 for v in (self.minimum_reduction, self.minimum_reapplication)):
            raise ValueError(
                "Redução/reaplicação mínimas devem estar em (0, 100] pontos percentuais"
            )
        if self.max_gap_seconds <= 0:
            raise ValueError("max-gap-seconds deve ser positivo")


_strings = [
    "EventType",
    "TimeReference",
    "EventStatus",
    "EventLimitations",
    "RecoveryOutcome",
    "RecoveryExtent",
    "FullThrottleStatus",
    "BrakingAssociationStatus",
]
_integers = [
    "EventNumber",
    "FirstObservedCarRawRowIndex",
    "LastObservedCarRawRowIndex",
    "DetectionConfirmedCarRawRowIndex",
    "CarSampleCount",
    "FullThrottleSampleCount",
    "OverlapSampleCount",
    "OverlapOperationalSampleCount",
    "OverlapOperationalMaxConsecutiveSamples",
    "OverlapFullThrottleSampleCount",
    "OverlapFullThrottleMaxConsecutiveSamples",
    "RelatedBrakeEventNumber",
]
_numbers = [
    "ThrottleStartPercent",
    "ThrottleEndPercent",
    "ThrottleMinPercent",
    "ThrottleMaxPercent",
    "ThrottleChangePercentPoints",
    "MaxCarSampleGapMs",
    "EventDurationMinSeconds",
    "EventDurationMaxSeconds",
    "TimeToFullThrottleMinSeconds",
    "TimeToFullThrottleMaxSeconds",
    "OverlapThrottleMinPercent",
    "OverlapThrottleMaxPercent",
    "OverlapThrottleMedianPercent",
    "OverlapThrottleMeanPercent",
    "OverlapMaxCarSampleGapMs",
]
for _edge in EDGES:
    for _bound in ("Earliest", "Latest"):
        for _clock in ("SessionTime", "LapTime"):
            _numbers.append(f"{_edge}{_bound}{_clock}Seconds")
    _numbers.append(f"{_edge}CarSampleGapMs")
THROTTLE_SCHEMA = pa.schema(
    [
        pa.field(name, pa.int64() if name in ("Season", "Round", "LapNumber") else pa.string())
        for name in IDENTITY_FIELDS
    ]
    + [pa.field(name, pa.string()) for name in _strings]
    + [pa.field(name, pa.int64()) for name in _integers]
    + [pa.field(name, pa.float64()) for name in _numbers]
    + position_fields(EDGES),
    metadata={b"f1_analysis.throttle_schema_version": SCHEMA_VERSION.encode("ascii")},
)


def valid_throttle(value: object) -> bool:
    return bool(
        pd.api.types.is_number(value)
        and not pd.api.types.is_bool(value)
        and math.isfinite(value)
        and 0 <= value <= 100
    )


@dataclass(frozen=True)
class Sample:
    index: int
    time: float
    session_time: float | None
    lap_time: float
    throttle: float | None
    brake: bool | None


def _samples(car: pd.DataFrame, clock: str) -> list[Sample]:
    times, lap_times = seconds(car, clock), seconds(car, "Time")
    return [
        Sample(
            int(index),
            times.loc[index],
            times.loc[index] if clock == "SessionTime" else None,
            lap_times.loc[index],
            float(row["Throttle"]) if valid_throttle(row.get("Throttle")) else None,
            bool(row["Brake"]) if pd.api.types.is_bool(row.get("Brake")) else None,
        )
        for index, row in car.iterrows()
    ]


def _blocks(samples: list[Sample], parameters: ThrottleParameters, *, pedals: bool) -> list[tuple]:
    """Particione somente em memória; desconhecidos/gaps não viram valores válidos."""
    blocks, start, left_reason = [], None, "start_of_stream"
    for i, sample in enumerate(samples):
        reason = (
            "missing_timestamp"
            if pd.isna(sample.time)
            else "invalid_throttle"
            if sample.throttle is None
            else "unknown_brake"
            if pedals and sample.brake is None
            else None
        )
        if reason:
            if start is not None:
                blocks.append((start, i - 1, left_reason, reason))
            start, left_reason = None, reason
            continue
        if start is not None and sample.time - samples[i - 1].time > (
            parameters.max_gap_seconds + CLOCK_EPSILON_SECONDS
        ):
            blocks.append((start, i - 1, left_reason, "data_gap"))
            start, left_reason = None, "data_gap"
        if start is None:
            start = i
    if start is not None:
        blocks.append((start, len(samples) - 1, left_reason, "end_of_stream"))
    return blocks


def _bounds(event: dict, edge: str, pair: tuple[Sample, Sample] | None) -> None:
    if pair is None:
        return
    for bound, sample in zip(("Earliest", "Latest"), pair, strict=True):
        event[f"{edge}{bound}SessionTimeSeconds"] = sample.session_time
        event[f"{edge}{bound}LapTimeSeconds"] = sample.lap_time
    event[f"{edge}CarSampleGapMs"] = (pair[1].time - pair[0].time) * 1000


def _event(
    kind: str,
    body: list[Sample],
    start: tuple | None,
    end: tuple | None,
    clock: str,
    limitations: list[str],
    confirmed: Sample | None = None,
) -> dict:
    values = [sample.throttle for sample in body]
    gaps = [(b.time - a.time) * 1000 for a, b in zip(body, body[1:], strict=False)]
    movement = kind in ("throttle_reduction", "throttle_recovery")
    initial = start[0].throttle if start and movement else values[0]
    flags = list(limitations)
    if len(body) == 1:
        flags.append("single_sample")
    if confirmed is not None and confirmed.index > body[-1].index:
        flags.append("amplitude_confirmed_after_full_crossing")
    event = {
        "EventType": kind,
        "TimeReference": clock,
        "EventStatus": "complete" if start and end else "incomplete",
        "EventLimitations": ";".join(flags),
        "FirstObservedCarRawRowIndex": body[0].index,
        "LastObservedCarRawRowIndex": body[-1].index,
        "DetectionConfirmedCarRawRowIndex": confirmed.index if confirmed else None,
        "CarSampleCount": len(body),
        "MaxCarSampleGapMs": max(gaps, default=None),
        "ThrottleStartPercent": initial,
        "ThrottleEndPercent": values[-1],
        "ThrottleMinPercent": min(values),
        "ThrottleMaxPercent": max(values),
        "ThrottleChangePercentPoints": (
            min(values) - initial
            if kind == "throttle_reduction"
            else max(values) - initial
            if movement
            else None
        ),
        "BrakingAssociationStatus": "not_applicable",
    }
    _bounds(event, "EventStart", start)
    _bounds(event, "EventEnd", end)
    if start and end and end[1].time >= start[0].time:
        event["EventDurationMinSeconds"] = max(0, end[0].time - start[1].time)
        event["EventDurationMaxSeconds"] = end[1].time - start[0].time
    return event


def _longest_run(values: list[bool]) -> int:
    longest = current = 0
    for value in values:
        current = current + 1 if value else 0
        longest = max(longest, current)
    return longest


def _conditions(samples: list[Sample], clock: str, parameters: ThrottleParameters) -> list[dict]:
    events = []
    for first, last, left_reason, right_reason in _blocks(samples, parameters, pedals=True):
        for kind in ("brake_throttle_overlap", "coasting"):
            active = None
            for i in range(first, last + 2):
                sample = samples[i] if i <= last else None
                on = sample is not None and (
                    sample.brake and sample.throttle > 0
                    if kind == "brake_throttle_overlap"
                    else not sample.brake and sample.throttle <= parameters.near_zero_throttle
                )
                if on and active is None:
                    active = i
                if not on and active is not None:
                    start = (samples[active - 1], samples[active]) if active > first else None
                    end = (samples[i - 1], samples[i]) if i <= last else None
                    flags = ([] if start else [f"start:{left_reason}"]) + (
                        [] if end else [f"end:{right_reason}"]
                    )
                    body = samples[active:i]
                    event = _event(kind, body, start, end, clock, flags)
                    if kind == "brake_throttle_overlap":
                        values = pd.Series([s.throttle for s in body], dtype=float)
                        operational = values.gt(parameters.overlap_throttle).tolist()
                        full = values.ge(parameters.full_throttle).tolist()
                        event.update(
                            OverlapSampleCount=len(body),
                            OverlapThrottleMinPercent=values.min(),
                            OverlapThrottleMaxPercent=values.max(),
                            OverlapThrottleMedianPercent=values.median(),
                            OverlapThrottleMeanPercent=values.mean(),
                            OverlapMaxCarSampleGapMs=event["MaxCarSampleGapMs"],
                            OverlapOperationalSampleCount=sum(operational),
                            OverlapOperationalMaxConsecutiveSamples=_longest_run(operational),
                            OverlapFullThrottleSampleCount=sum(full),
                            OverlapFullThrottleMaxConsecutiveSamples=_longest_run(full),
                        )
                    events.append(event)
                    active = None
    return events


def _movements(samples: list[Sample], clock: str, parameters: ThrottleParameters) -> list[dict]:
    """Reversões cumulativas de amplitude configurada: interpretação retrospectiva.

    Extremos empatados usam a última amostra. O início é o primeiro movimento
    após o extremo; confirmed aponta a amostra posterior que atingiu a amplitude.
    Retornos a full sem reaplicação relevante recebem início desconhecido.
    """
    events = []
    for first, last, _left_reason, right_reason in _blocks(samples, parameters, pedals=False):
        crossings = [
            i
            for i in range(first + 1, last + 1)
            if samples[i - 1].throttle < parameters.full_throttle <= samples[i].throttle
        ]
        assigned = set()

        def movement(
            direction: str,
            anchor: int,
            finish: int,
            confirmation: int,
            end_pair: tuple | None,
            outcome: str | None,
            full_index: int | None = None,
            *,
            block_end_reason: str = right_reason,
            block_first: int = first,
            block_left_reason: str = _left_reason,
        ) -> None:
            kind = "throttle_reduction" if direction == "down" else "throttle_recovery"
            flags = [] if end_pair else [f"end:{block_end_reason}"]
            # Um bloco iniciado com pedal parcial pode já estar em movimento.
            # Sem extremo anterior observado, não fabrique seu início. Os limites
            # físicos operacionais 0/100 ainda permitem observar saída do extremo.
            known_start = anchor != block_first or samples[anchor].throttle == (
                100 if direction == "down" else 0
            )
            start_pair = (samples[anchor], samples[anchor + 1]) if known_start else None
            if not known_start:
                flags += [f"start:{block_left_reason}", "initial_partial_throttle"]
            event = _event(
                kind,
                samples[anchor + 1 if known_start else anchor : finish + 1],
                start_pair,
                end_pair,
                clock,
                flags,
                samples[confirmation],
            )
            if kind == "throttle_recovery":
                event.update(
                    RecoveryOutcome=outcome,
                    RecoveryExtent="full_throttle" if full_index is not None else "partial",
                    FullThrottleStatus="not_reached",
                    FullThrottleSampleCount=0,
                )
                if full_index is not None:
                    full_details(event, full_index)
                    if known_start:
                        event["TimeToFullThrottleMinSeconds"] = event["EventDurationMinSeconds"]
                        event["TimeToFullThrottleMaxSeconds"] = event["EventDurationMaxSeconds"]
            events.append(event)

        def full_details(
            event: dict, index: int, *, matched: set[int] = assigned, block_last: int = last
        ) -> None:
            matched.add(index)
            end = index
            while end < block_last and samples[end + 1].throttle >= parameters.full_throttle:
                end += 1
            count = end - index + 1
            status = (
                "confirmed_samples"
                if count >= 2
                else "isolated"
                if end < block_last
                else "unconfirmed_boundary"
            )
            event.update(FullThrottleSampleCount=count, FullThrottleStatus=status)
            if count == 1:
                event["EventLimitations"] = ";".join(
                    filter(None, [event["EventLimitations"], f"full_throttle:{status}"])
                )

        direction = None
        high = low = anchor = confirmation = first
        for i in range(first + 1, last + 1):
            value = samples[i].throttle
            if direction is None:
                if value >= samples[high].throttle:
                    high = i
                if value <= samples[low].throttle:
                    low = i
                if samples[high].throttle - value >= parameters.minimum_reduction:
                    direction, anchor, confirmation, low = "down", high, i, i
                elif value - samples[low].throttle >= parameters.minimum_reapplication:
                    direction, anchor, confirmation, high = "up", low, i, i
            elif direction == "down":
                if value <= samples[low].throttle:
                    low = i
                if value - samples[low].throttle >= parameters.minimum_reapplication:
                    movement(
                        "down", anchor, low, confirmation, (samples[low], samples[low + 1]), None
                    )
                    direction, anchor, confirmation, high = "up", low, i, i
            else:
                if value >= samples[high].throttle:
                    high = i
                if samples[high].throttle - value >= parameters.minimum_reduction:
                    movement(
                        "up",
                        anchor,
                        high,
                        confirmation,
                        (samples[high], samples[high + 1]),
                        "interrupted",
                    )
                    direction, anchor, confirmation, low = "down", high, i, i
            if direction == "up":
                reached = next((j for j in crossings if anchor < j <= i), None)
                if reached is not None:
                    movement(
                        "up",
                        anchor,
                        reached,
                        confirmation,
                        (samples[reached - 1], samples[reached]),
                        "full_throttle",
                        reached,
                    )
                    direction, high, low = None, i, i
        if direction is not None:
            movement(
                direction,
                anchor,
                last,
                confirmation,
                None,
                "incomplete" if direction == "up" else None,
            )
        for index in crossings:
            if index in assigned:
                continue
            event = _event(
                "throttle_recovery",
                [samples[index]],
                None,
                (samples[index - 1], samples[index]),
                clock,
                ["reapplication_not_delimited"],
                samples[index],
            )
            event.update(RecoveryOutcome="full_throttle", RecoveryExtent="full_throttle")
            full_details(event, index)
            events.append(event)
    return events


def detect_throttle_events(
    car: pd.DataFrame, clock: str, parameters: ThrottleParameters
) -> list[dict]:
    samples = _samples(car, clock)
    events = _movements(samples, clock, parameters) + _conditions(samples, clock, parameters)
    events.sort(
        key=lambda event: (
            event["FirstObservedCarRawRowIndex"],
            EVENT_TYPES.index(event["EventType"]),
        )
    )
    for number, event in enumerate(events, 1):
        event["EventNumber"] = number
    return events


def throttle_quality(car: pd.DataFrame, events: list[dict], parameters: ThrottleParameters) -> dict:
    values = car.get("Throttle", pd.Series(pd.NA, index=car.index))
    valid = values.map(valid_throttle)
    numeric = values.map(lambda v: pd.api.types.is_number(v) and not pd.api.types.is_bool(v))
    missing = values.isna()
    brake = car.get("Brake", pd.Series(pd.NA, index=car.index))
    braking = brake.map(lambda v: pd.api.types.is_bool(v) and bool(v))
    throttle = values.where(valid).astype(float)
    overlap = throttle.loc[valid & braking & throttle.gt(0)]
    counts = {
        "(0,near_zero]": int(overlap.le(parameters.near_zero_throttle).sum()),
        "(near_zero,operational]": int(
            (
                overlap.gt(parameters.near_zero_throttle) & overlap.le(parameters.overlap_throttle)
            ).sum()
        ),
        "(operational,full)": int(
            (overlap.gt(parameters.overlap_throttle) & overlap.lt(parameters.full_throttle)).sum()
        ),
        "[full,100]": int(overlap.ge(parameters.full_throttle).sum()),
    }
    recovery = [event for event in events if event["EventType"] == "throttle_recovery"]
    return {
        "throttle_dtype": str(values.dtype),
        "car_samples": len(car),
        "valid_throttle_samples": int(valid.sum()),
        "missing_throttle_samples": int(missing.sum()),
        "invalid_type_throttle_samples": int((~missing & ~numeric).sum()),
        "out_of_range_throttle_samples": int((~missing & numeric & ~valid).sum()),
        "out_of_range_throttle_values": dict(
            Counter(str(v) for v in values.loc[~missing & numeric & ~valid])
        ),
        "event_counts": dict(Counter(event["EventType"] for event in events)),
        "recovery_outcomes": dict(Counter(event["RecoveryOutcome"] for event in recovery)),
        "full_throttle_statuses": dict(Counter(event["FullThrottleStatus"] for event in recovery)),
        "time_to_full_throttle_available": sum(
            "TimeToFullThrottleMinSeconds" in event for event in recovery
        ),
        "incomplete_recoveries": sum(event["EventStatus"] == "incomplete" for event in recovery),
        "full_returns_without_time_to_full": sum(
            event["RecoveryOutcome"] == "full_throttle"
            and "TimeToFullThrottleMinSeconds" not in event
            for event in recovery
        ),
        "incomplete_events": sum(event["EventStatus"] == "incomplete" for event in events),
        "single_sample_events": sum(event["CarSampleCount"] == 1 for event in events),
        "overlap_samples": len(overlap),
        "overlap_operational_samples": int(overlap.gt(parameters.overlap_throttle).sum()),
        "overlap_band_counts": counts,
        "overlap_band_percentages": {
            name: 100 * count / len(overlap) if len(overlap) else None
            for name, count in counts.items()
        },
    }
