"""Validação sem ordenar, deduplicar, interpolar ou preencher amostras."""

import math
from dataclasses import asdict, dataclass

import pandas as pd

# Margem numérica da comparação, não tolerância de associação espacial.
CLOCK_EPSILON_SECONDS = 1e-6


@dataclass(frozen=True)
class Parameters:
    max_gap_seconds: float = 1.0
    # Compatibilidade da CLI/proveniência; a Etapa 4.1 não calcula nearest/delta.
    position_warning_ms: float = 150.0

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} deve ser finito e positivo")


def seconds(frame: pd.DataFrame, name: str) -> pd.Series:
    """Ausência/tipo inválido fica desconhecido, nunca vira zero ou nanossegundos."""
    if name not in frame or not pd.api.types.is_timedelta64_dtype(frame[name].dtype):
        return pd.Series(float("nan"), index=frame.index, dtype=float)
    return frame[name].dt.total_seconds()


def _timestamps(frame: pd.DataFrame, name: str, max_gap: float) -> dict:
    valid_type = name in frame and (
        pd.api.types.is_datetime64_any_dtype(frame[name].dtype)
        if name == "Date"
        else pd.api.types.is_timedelta64_dtype(frame[name].dtype)
    )
    values = frame[name] if name == "Date" and valid_type else seconds(frame, name)
    # dropna apenas nesta estatística; as amostras do stream permanecem intactas.
    known = values.dropna()
    gaps = known.diff()
    if name == "Date" and valid_type:
        gaps = gaps.dt.total_seconds()
    return {
        "dtype": str(frame[name].dtype) if name in frame else None,
        "valid_type": valid_type,
        "missing": int(values.isna().sum()),
        "duplicates": int(known.duplicated().sum()),
        "backwards": int(gaps.lt(0).sum()),
        "large_gaps": int(gaps.gt(max_gap + CLOCK_EPSILON_SECONDS).sum()),
        "median_interval_seconds": gaps.median() if len(known) > 1 else None,
        "max_interval_seconds": gaps.max() if len(known) > 1 else None,
    }


def _stream(frame: pd.DataFrame, name: str, parameters: Parameters) -> dict:
    required = ("Brake",) if name == "car" else ("X", "Y", "Z", "Status")
    channels = {}
    for field in required:
        values = frame.get(field, pd.Series(pd.NA, index=frame.index))
        if field == "Brake":
            valid = values.map(pd.api.types.is_bool)
        elif field == "Status":
            valid = values.map(lambda v: isinstance(v, str) and bool(v.strip()))
        else:
            valid = values.map(
                lambda v: (
                    pd.api.types.is_number(v) and not pd.api.types.is_bool(v) and math.isfinite(v)
                )
            )
        channels[field] = {
            "dtype": str(values.dtype) if field in frame else None,
            "missing": int(values.isna().sum()),
            "invalid_nonmissing": int((~valid & values.notna()).sum()),
        }
    return {
        "samples": len(frame),
        "missing_columns": [field for field in (*required, "Time") if field not in frame],
        "timestamps": {
            field: _timestamps(frame, field, parameters.max_gap_seconds)
            for field in ("SessionTime", "Time", "Date")
        },
        "channels": channels,
    }


def _clock_evidence(car: pd.DataFrame, pos: pd.DataFrame, clock: str) -> dict:
    """Compare origens com Date e, para SessionTime, também com o Time da volta.

    Basta uma evidência completa consistente; qualquer contradição observada
    impede o match. Ausência de evidência não comprova um relógio compartilhado.
    """
    evidence = {}
    for anchor in ("Date", "Time") if clock == "SessionTime" else ("Date",):
        origins = []
        complete = True
        for frame in (car, pos):
            valid_clock = clock in frame and pd.api.types.is_timedelta64_dtype(frame[clock])
            valid_anchor = anchor in frame and (
                pd.api.types.is_datetime64_any_dtype(frame[anchor])
                if anchor == "Date"
                else pd.api.types.is_timedelta64_dtype(frame[anchor])
            )
            if not valid_clock or not valid_anchor or frame.empty:
                complete = False
                continue
            offsets = frame[anchor] - frame[clock]
            complete = complete and not offsets.isna().any()
            origins.extend(offsets.dropna().tolist())
        spread = (max(origins) - min(origins)).total_seconds() if origins else None
        evidence[anchor] = {
            "difference": f"{anchor} - {clock}",
            "complete": bool(complete),
            "origin": str(origins[0]) if origins else None,
            "spread_seconds": spread,
        }
    contradictory = any(
        item["spread_seconds"] is not None and item["spread_seconds"] > CLOCK_EPSILON_SECONDS
        for item in evidence.values()
    )
    proven = any(item["complete"] for item in evidence.values()) and not contradictory
    return {"shared_clock": proven, "contradictory": contradictory, "evidence": evidence}


def validate_streams(
    data: pd.DataFrame, parameters: Parameters
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    if not data.columns.is_unique or "DataStream" not in data:
        raise ValueError("Telemetria exige colunas únicas e DataStream")
    if not data["DataStream"].isin(("car", "pos")).all():
        raise ValueError("DataStream desconhecido ou ausente")
    # Índice posicional estável permite reencontrar cada amostra no Parquet raw.
    data = data.reset_index(drop=True)
    car, pos = (data.loc[data["DataStream"].eq(name)].copy() for name in ("car", "pos"))
    audit = {name: _stream(frame, name, parameters) for name, frame in (("car", car), ("pos", pos))}
    clocks = {name: _clock_evidence(car, pos, name) for name in ("SessionTime", "Time")}

    def usable(name: str, stream: str) -> bool:
        stats = audit[stream]["timestamps"][name]
        return bool(
            stats["valid_type"]
            and stats["missing"] < audit[stream]["samples"]
            and not stats["duplicates"]
            and not stats["backwards"]
        )

    # Não mude de relógio para esconder contradições de SessionTime/Date/Time.
    clock = next((name for name in clocks if usable(name, "car")), None)
    position_reason = "no_car_clock"
    if clock:
        if pos.empty:
            position_reason = "missing_pos_stream"
        elif not usable(clock, "pos") or audit["pos"]["timestamps"][clock]["missing"]:
            position_reason = "invalid_pos_timestamps"
        elif clocks["SessionTime"]["contradictory"] or not clocks[clock]["shared_clock"]:
            position_reason = "unverified_clock_origin"
        else:
            position_reason = "available"
    audit.update(time_reference=clock, clocks=clocks, position_availability=position_reason)
    for stream in ("car", "pos"):
        audit[f"{stream}_samples"] = audit[stream]["samples"]
        stats = audit[stream]["timestamps"][clock or "SessionTime"]
        audit[f"{stream}_duplicate_timestamps"] = stats["duplicates"]
        audit[f"{stream}_missing_timestamps"] = stats["missing"]
    return car, pos, audit
