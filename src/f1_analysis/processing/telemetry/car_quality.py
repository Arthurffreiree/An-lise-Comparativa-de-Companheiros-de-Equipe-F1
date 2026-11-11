"""Critérios operacionais de qualidade car, calibrados inicialmente em Monza 2026.

Não corrigem amostras nem certificam física. Repetição sem evidência adicional
fica unconfirmed. Nenhum canal pos participa das decisões.
"""

import math
from dataclasses import asdict, dataclass

import pandas as pd

from f1_analysis.processing.telemetry.temporal_validation import (
    CLOCK_EPSILON_SECONDS,
    _clock_evidence,
    seconds,
)

# Tokens acrescentados a EventLimitations nas Etapas 4.1/4.2.
METRIC_EXCLUSION_TOKENS = ("frozen_car_channels", "throttle_above_100")
INFORMATIVE_TOKENS = ("constant_motion_channels",)


@dataclass(frozen=True)
class CarQualityParameters:
    freeze_min_samples: int = 5
    freeze_min_seconds: float = 1.0
    max_plausible_acceleration_ms2: float = 35.0
    max_plausible_deceleration_ms2: float = 100.0
    max_valid_speed_kmh: float = 400.0

    def __post_init__(self):
        if type(self.freeze_min_samples) is not int or self.freeze_min_samples < 2:
            raise ValueError("freeze_min_samples deve ser inteiro >= 2")
        if any(not math.isfinite(v) or v <= 0 for v in asdict(self).values()):
            raise ValueError("Parâmetros de qualidade devem ser finitos e positivos")


def add_quality_arguments(parser):
    for name, default in asdict(CarQualityParameters()).items():
        parser.add_argument("--" + name.replace("_", "-"), type=type(default), default=default)


def finite_number(value):
    return bool(
        pd.api.types.is_number(value) and not pd.api.types.is_bool(value) and math.isfinite(value)
    )


def assess_car_quality(car, parameters, max_gap_seconds):
    """Retorne trechos, saltos e throttle >100 com índices raw, sem alterar o frame."""
    times, lap_times = seconds(car, "SessionTime"), seconds(car, "Time")
    known = times.dropna()
    audit = {
        "status": "available",
        "max_gap_seconds": max_gap_seconds,
        "constant_motion_runs": [],
        "implausible_speed_steps": [],
        "throttle_above_100_samples": [],
    }
    if (
        known.empty
        or known.duplicated().any()
        or known.diff().lt(0).any()
        or _clock_evidence(car, car, "SessionTime")["contradictory"]
    ):
        audit.update(status="unavailable", reason="invalid_car_session_clock")
        return audit
    speed = car.get("Speed", pd.Series(None, index=car.index, dtype=object)).tolist()
    valid = [finite_number(v) and 0 <= v <= parameters.max_valid_speed_kmh for v in speed]
    ts, lt, indices = times.tolist(), lap_times.tolist(), car.index.tolist()

    def adjacent(i, j):
        return (
            valid[i]
            and valid[j]
            and finite_number(ts[i])
            and finite_number(ts[j])
            and 0 < ts[j] - ts[i] <= max_gap_seconds + CLOCK_EPSILON_SECONDS
        )

    steps = {}
    for i in range(len(car) - 1):
        j = i + 1
        if not adjacent(i, j):
            continue
        acceleration = (speed[j] - speed[i]) / 3.6 / (ts[j] - ts[i])
        if (
            acceleration > parameters.max_plausible_acceleration_ms2
            or acceleration < -parameters.max_plausible_deceleration_ms2
        ):
            step = {
                "first_raw_row_index": int(indices[i]),
                "last_raw_row_index": int(indices[j]),
                "start_session_seconds": ts[i],
                "end_session_seconds": ts[j],
                "start_lap_seconds": lt[i],
                "end_lap_seconds": lt[j],
                "speed_before_kmh": speed[i],
                "speed_after_kmh": speed[j],
                "acceleration_ms2": acceleration,
            }
            audit["implausible_speed_steps"].append(step)
            steps[i] = step
    channels = ("Speed", "RPM", "nGear")
    missing = [c for c in channels if c not in car]
    audit["missing_motion_columns"] = missing
    if not missing:
        values = [
            tuple(sample) if all(finite_number(v) for v in sample) else None
            for sample in car[list(channels)].itertuples(index=False, name=None)
        ]
        i = 0
        while i < len(car):
            j = i
            if values[i] is not None and valid[i] and finite_number(ts[i]):
                while j + 1 < len(car) and adjacent(j, j + 1) and values[j + 1] == values[i]:
                    j += 1
                if (
                    j - i + 1 >= parameters.freeze_min_samples
                    and ts[j] - ts[i] >= parameters.freeze_min_seconds - CLOCK_EPSILON_SECONDS
                ):
                    section, evidence = car.iloc[i : j + 1], []
                    if speed[i] > 0 and any(
                        pd.api.types.is_bool(v) and v for v in section.get("Brake", [])
                    ):
                        evidence.append("brake_at_constant_speed")
                    if any(finite_number(v) and v > 100 for v in section.get("Throttle", [])):
                        evidence.append("throttle_above_100")
                    if j in steps:
                        evidence.append("implausible_exit_step")
                    audit["constant_motion_runs"].append(
                        {
                            "first_raw_row_index": int(indices[i]),
                            "last_raw_row_index": int(indices[j]),
                            "start_session_seconds": ts[i],
                            "end_session_seconds": ts[j],
                            "start_lap_seconds": lt[i],
                            "end_lap_seconds": lt[j],
                            "sample_count": j - i + 1,
                            "values": dict(zip(channels, values[i], strict=True)),
                            "evidence": evidence,
                            "classification": "invalid" if evidence else "unconfirmed",
                        }
                    )
            i = j + 1
    # Throttle >100 é inválido por definição. Fora dos trechos invalid, defeitos curtos
    # demais para a regra de trechos (ex.: <5 amostras) ainda ficam auditados.
    invalid_rows = [
        (run["first_raw_row_index"], run["last_raw_row_index"])
        for run in audit["constant_motion_runs"]
        if run["classification"] == "invalid"
    ]
    throttle = car.get("Throttle", pd.Series(None, index=car.index, dtype=object)).tolist()
    brake = car.get("Brake", pd.Series(None, index=car.index, dtype=object)).tolist()
    audit["throttle_above_100_samples"] = [
        {
            "raw_row_index": int(indices[i]),
            "session_seconds": ts[i],
            "lap_seconds": lt[i],
            "speed_kmh": speed[i],
            "throttle": throttle[i],
            "brake": bool(brake[i]) if pd.api.types.is_bool(brake[i]) else None,
        }
        for i in range(len(car))
        if finite_number(throttle[i])
        and throttle[i] > 100
        and not any(first <= indices[i] <= last for first, last in invalid_rows)
    ]
    return audit


def _edge_names(kind):
    return ("BrakeStart", "BrakeEnd") if kind == "braking" else ("EventStart", "EventEnd")


def _observed_column(kind):
    return "ObservedBrakeCarRawRowIndex" if kind == "braking" else "ObservedCarRawRowIndex"


def event_interval(row, kind, car):
    """Envelope SessionTime conhecido; censuras usam só o fragmento observado."""
    if row.get("TimeReference") != "SessionTime":
        return None, "unsupported_event_clock"
    start, end = _edge_names(kind)
    observed = _observed_column(kind)
    times, interval, fallback = seconds(car, "SessionTime"), [], False
    for edge, order, prefix in (
        (start, ("Earliest", "Latest"), "First"),
        (end, ("Latest", "Earliest"), "Last"),
    ):
        value = next(
            (
                row.get(f"{edge}{bound}SessionTimeSeconds")
                for bound in order
                if finite_number(row.get(f"{edge}{bound}SessionTimeSeconds"))
            ),
            None,
        )
        if value is None:
            index = row.get(f"{prefix}{observed}")
            value = times.get(index) if index is not None else None
            fallback = True
        if not finite_number(value):
            return None, "undetermined_event_interval"
        interval.append(float(value))
    if interval[1] < interval[0]:
        return None, "inverted_event_interval"
    return tuple(interval), "observed_interval_fallback" if fallback else None


def marking_interval(row, kind, car, max_gap_seconds):
    """Envelope de marcação: borda externa desconhecida inclui a vizinha car adjacente.

    Quando o próprio defeito censura a borda (ex.: throttle 104 congelado antes do
    primeiro valor válido), o fragmento observado começa logo após o trecho. Incluir
    a amostra car imediatamente vizinha ao fragmento, se não houver gap, permite
    marcar o defeito que causou a censura. A ligação temporal da 5.2 continua usando
    somente event_interval.
    """
    interval, issue = event_interval(row, kind, car)
    if interval is None:
        return None, issue
    start, end = _edge_names(kind)
    observed = _observed_column(kind)
    times = seconds(car, "SessionTime")
    lo, hi = interval
    for outer, prefix, step in (
        (f"{start}EarliestSessionTimeSeconds", "First", -1),
        (f"{end}LatestSessionTimeSeconds", "Last", 1),
    ):
        index = row.get(f"{prefix}{observed}")
        if finite_number(row.get(outer)) or not finite_number(index):
            continue
        if int(index) not in times.index:
            continue
        position = times.index.get_loc(int(index))
        neighbor = position + step
        if not 0 <= neighbor < len(times):
            continue
        own, value = times.iloc[position], times.iloc[neighbor]
        if (
            finite_number(own)
            and finite_number(value)
            and abs(value - own) <= max_gap_seconds + CLOCK_EPSILON_SECONDS
        ):
            lo, hi = (min(lo, float(value)), hi) if step < 0 else (lo, max(hi, float(value)))
    return (lo, hi), issue


def mark_event_quality(events, car, quality, kind):
    """Acrescente somente tokens; não altere status, limites, posições ou associações.

    frozen_car_channels: envelope de marcação intersecta trecho invalid.
    throttle_above_100: envelope contém throttle >100 fora dos trechos invalid.
    Ambos excluem o evento de métricas; constant_motion_channels é informativo.
    """
    issues = []
    for event in events:
        interval, issue = marking_interval(event, kind, car, quality["max_gap_seconds"])
        if interval is None:
            issues.append({"event_number": event["EventNumber"], "reason": issue})
            continue
        lo = interval[0] - CLOCK_EPSILON_SECONDS
        hi = interval[1] + CLOCK_EPSILON_SECONDS
        flags = list(filter(None, event["EventLimitations"].split(";")))
        tokens = [
            "frozen_car_channels"
            if run["classification"] == "invalid"
            else "constant_motion_channels"
            for run in quality["constant_motion_runs"]
            if run["start_session_seconds"] <= hi and run["end_session_seconds"] >= lo
        ]
        if any(
            finite_number(sample["session_seconds"]) and lo <= sample["session_seconds"] <= hi
            for sample in quality["throttle_above_100_samples"]
        ):
            tokens.append("throttle_above_100")
        for token in tokens:
            if token not in flags:
                flags.append(token)
        event["EventLimitations"] = ";".join(flags)
    return issues
