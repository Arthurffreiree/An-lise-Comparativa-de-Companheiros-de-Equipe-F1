"""Pleno observado em car, sem preencher lacunas ou inferir continuidade física."""

import pandas as pd

from f1_analysis.processing.telemetry.car_quality import finite_number
from f1_analysis.processing.telemetry.temporal_validation import (
    CLOCK_EPSILON_SECONDS as EPS,
)
from f1_analysis.processing.telemetry.temporal_validation import _clock_evidence, seconds
from f1_analysis.processing.telemetry.throttle_events import valid_throttle


def prepare_car(data, quality, params):
    """Preserve a ordem e os índices raw; reutilize a auditoria car_quality persistida."""
    del params  # A máscara de qualidade não depende do limiar de pleno.
    frame = data.reset_index(drop=True) if data is not None else pd.DataFrame()
    car = frame.loc[frame.DataStream.eq("car")].copy() if "DataStream" in frame else pd.DataFrame()
    times, lap_times = seconds(car, "SessionTime"), seconds(car, "Time")
    known = times.dropna()
    limitations = []
    clock_valid = bool(
        not car.empty
        and not times.isna().any()
        and not known.duplicated().any()
        and not known.diff().lt(0).any()
        and not _clock_evidence(car, car, "SessionTime")["contradictory"]
    )
    if not clock_valid:
        limitations.append("invalid_car_session_clock")
    if not quality or quality.get("status") != "available":
        limitations.append("car_quality_unavailable")
    quality = quality or {}
    invalid = [
        run for run in quality.get("constant_motion_runs", []) if run["classification"] == "invalid"
    ]
    samples = []
    for index, row in car.iterrows():
        flags = []
        time = times.loc[index]
        throttle = row.get("Throttle")
        if not finite_number(time):
            flags.append("missing_timestamp")
        if not valid_throttle(throttle):
            flags.append("invalid_throttle")
        if any(run["first_raw_row_index"] <= index <= run["last_raw_row_index"] for run in invalid):
            flags.append("frozen_car_channels")
        brake = row.get("Brake")
        samples.append(
            {
                "raw_index": int(index),
                "time": float(time) if finite_number(time) else None,
                "lap_time": float(lap_times.loc[index])
                if finite_number(lap_times.loc[index])
                else None,
                "throttle": float(throttle) if valid_throttle(throttle) else None,
                "brake": bool(brake) if pd.api.types.is_bool(brake) else None,
                "valid": not flags,
                "limitations": flags,
            }
        )
    return {
        "car": car,
        "samples": samples,
        "quality": quality,
        "clock_valid": clock_valid,
        "limitations": limitations,
    }


def interval_quality(context, start, end, params):
    """Confira cobertura por observações que envolvem o intervalo, sem extrapolar."""
    flags = list(context["limitations"])
    result = {
        "CoverageStatus": "insufficient_data",
        "Limitations": flags,
        "InvalidSampleCount": 0,
        "SampleCount": 0,
        "MaxGapSeconds": None,
    }
    if not finite_number(start) or not finite_number(end) or end < start - EPS:
        flags.append("invalid_interval")
        return result
    if not context["clock_valid"]:
        return result
    samples = context["samples"]
    left = [i for i, s in enumerate(samples) if s["time"] <= start + EPS]
    right = [i for i, s in enumerate(samples) if s["time"] >= end - EPS]
    if not left or not right:
        flags.append("interval_outside_car_coverage")
        return result
    a, b = left[-1], right[0]
    enclosed = samples[a : b + 1]
    invalid = [s for s in enclosed if not s["valid"]]
    gaps = [b["time"] - a["time"] for a, b in zip(enclosed, enclosed[1:], strict=False)]
    result.update(
        InvalidSampleCount=len(invalid),
        SampleCount=len(enclosed),
        MaxGapSeconds=max(gaps, default=0.0),
    )
    if invalid:
        flags.extend(sorted({flag for s in invalid for flag in s["limitations"]}))
    if any(gap > params.max_gap_seconds + EPS for gap in gaps):
        flags.append("car_data_gap")
    blocking = bool(flags)
    for run in context["quality"].get("constant_motion_runs", []):
        if (
            run["classification"] == "unconfirmed"
            and run["start_session_seconds"] <= end + EPS
            and run["end_session_seconds"] >= start - EPS
        ):
            flags.append("constant_motion_channels")
    for step in context["quality"].get("implausible_speed_steps", []):
        if (
            step["start_session_seconds"] <= end + EPS
            and step["end_session_seconds"] >= start - EPS
        ):
            flags.append("implausible_speed_step_context")
    result["Limitations"] = sorted(set(flags))
    result["CoverageStatus"] = "insufficient_data" if blocking else "covered"
    return result


def _runs(samples, params, *, shallow=None):
    """Retorne sequências; shallow só liga amostras para um contrafactual diagnóstico."""
    runs, current = [], []
    shallow = shallow or set()
    previous = None

    def finish():
        if not current:
            return
        # No contrafactual, a queda rasa foi observada, não é uma lacuna de dados.
        # Conte os gaps de aquisição incluindo essas observações intermediárias;
        # SampleCount/RawRowIndices continuam contando somente o pleno observado.
        enclosed = (
            [s for s in samples if current[0]["time"] <= s["time"] <= current[-1]["time"]]
            if shallow
            else current
        )
        gaps = [b["time"] - a["time"] for a, b in zip(enclosed, enclosed[1:], strict=False)]
        runs.append(
            {
                "StartSessionTimeSeconds": current[0]["time"],
                "EndSessionTimeSeconds": current[-1]["time"],
                "DurationSeconds": current[-1]["time"] - current[0]["time"],
                "SampleCount": len(current),
                "MaxGapSeconds": max(gaps, default=0.0),
                "BrakeSamples": sum(s["brake"] is True for s in current),
                "RawRowIndices": [s["raw_index"] for s in current],
            }
        )
        current.clear()

    for sample in samples:
        contiguous = (
            previous is not None
            and finite_number(previous["time"])
            and finite_number(sample["time"])
            and 0 < sample["time"] - previous["time"] <= params.max_gap_seconds + EPS
        )
        if not contiguous:
            finish()
        full = sample["valid"] and sample["throttle"] >= params.full_throttle_threshold
        if full:
            current.append(sample)
        elif sample["raw_index"] not in shallow or not sample["valid"]:
            finish()
        previous = sample
    finish()
    return runs


def _shallow_indices(samples, params, reduction_intervals):
    """Classifique blocos parciais inteiros, sem separar a recuperação da redução.

    Um bloco que intersecta qualquer redução 4.2 não é uma queda rasa, mesmo nas
    amostras de recuperação posteriores ao fim observado daquele evento.
    """
    shallow, current = set(), []
    previous = None

    def finish():
        if current and not any(
            lo <= current[-1]["time"] + EPS and hi >= current[0]["time"] - EPS
            for lo, hi in reduction_intervals
        ):
            shallow.update(s["raw_index"] for s in current)
        current.clear()

    for sample in samples:
        if previous is not None and (
            not finite_number(sample["time"])
            or not finite_number(previous["time"])
            or sample["time"] - previous["time"] > params.max_gap_seconds + EPS
        ):
            finish()
        if sample["valid"] and sample["throttle"] < params.full_throttle_threshold:
            current.append(sample)
        else:
            finish()
        previous = sample
    finish()
    return shallow


def measure_full_throttle(context, start, end, params, reduction_intervals=()):
    """Meça todos os retornos observados, inclusive abaixo do limiar e do piso amostral.

    ShallowDipIgnoredRuns é um contrafactual que ignora quedas válidas sem evento;
    nunca é evidência para votos de produção. Amostras inválidas continuam rompendo-o.
    """
    quality = interval_quality(context, start, end, params)
    samples = [
        s
        for s in context["samples"]
        if finite_number(s["time"])
        and finite_number(start)
        and finite_number(end)
        and start - EPS <= s["time"] <= end + EPS
    ]
    shallow = _shallow_indices(context["samples"], params, reduction_intervals).intersection(
        s["raw_index"] for s in samples
    )
    shallow_count = 0
    previous_shallow, previous_time = False, None
    for sample in samples:
        active = sample["raw_index"] in shallow
        if active and (
            not previous_shallow
            or previous_time is None
            or sample["time"] - previous_time > params.max_gap_seconds + EPS
        ):
            shallow_count += 1
        previous_shallow, previous_time = active, sample["time"]
    runs = _runs(samples, params)
    alternative = _runs(samples, params, shallow=shallow)
    best = max(runs, key=lambda r: (r["DurationSeconds"], r["SampleCount"]), default=None)
    brake_count = sum(
        s["valid"] and s["throttle"] >= params.full_throttle_threshold and s["brake"] is True
        for s in samples
    )
    flags = list(quality["Limitations"])
    if brake_count:
        flags.append("brake_during_full_throttle")
    if shallow_count:
        flags.append("shallow_throttle_dips")
    if any(s["brake"] is None for s in samples):
        flags.append("unknown_brake_context")
    return {
        **quality,
        "FullThrottleRuns": runs,
        "FullThrottleDurationSeconds": best["DurationSeconds"] if best else 0.0,
        "FullThrottleSampleCount": best["SampleCount"] if best else 0,
        "BrakeSamplesDuringFullThrottle": brake_count,
        "ShallowDipCount": shallow_count,
        "ShallowDipSampleCount": len(shallow),
        "ShallowDipRawRowIndices": sorted(shallow),
        "ShallowDipIgnoredRuns": alternative,
        "ShallowDipIgnoredDurationSeconds": max(
            (r["DurationSeconds"] for r in alternative), default=0.0
        ),
        "Limitations": sorted(set(flags)),
    }


def effective_full_throttle_duration(observation, params):
    """Maior sequência observada que cumpre o piso de amostras, antes do limiar."""
    return max(
        (
            float(r["DurationSeconds"])
            for r in observation.get("FullThrottleRuns", [])
            if r["SampleCount"] >= params.min_full_throttle_samples
            and r["MaxGapSeconds"] <= params.max_gap_seconds + EPS
        ),
        default=0.0,
    )


def sustained_full_throttle_duration(context, start, end, params):
    """Maior pleno efetivo observado em [start, end]; defeitos só rompem as sequências.

    Serve de evidência positiva de retorno ao pleno. Um valor abaixo do limiar não
    prova ausência de pleno quando o intervalo contém gaps ou amostras inválidas.
    """
    if not finite_number(start) or not finite_number(end) or end < start - EPS:
        return 0.0
    samples = [
        s
        for s in context["samples"]
        if finite_number(s["time"]) and start - EPS <= s["time"] <= end + EPS
    ]
    return effective_full_throttle_duration({"FullThrottleRuns": _runs(samples, params)}, params)
