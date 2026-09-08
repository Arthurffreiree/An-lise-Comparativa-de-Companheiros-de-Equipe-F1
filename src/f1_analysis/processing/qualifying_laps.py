"""Prepare voltas de Q sem carregar sessões, telemetria ou acessar a rede."""

import logging
import math
from collections import Counter
from pathlib import Path

import pandas as pd

from f1_analysis.config.settings import Settings
from f1_analysis.utils.paths import SessionKey, laps_path, session_path
from f1_analysis.utils.storage import read_json, write_parquet

logger = logging.getLogger(__name__)

PUSH_LAP_THRESHOLD = 1.02
QUALIFYING_SEGMENTS = ("Q1", "Q2", "Q3")
DRY_COMPOUNDS = {"SOFT", "MEDIUM", "HARD"}
WET_COMPOUNDS = {"INTERMEDIATE", "WET"}
# FastF1 3.8.3, _api.track_status_data: 7 ainda não significa pista liberada.
# O código 3 não tem semântica documentada e permanece desconhecido.
TRACK_STATUS_REASONS = {
    "2": "yellow_flag",
    "4": "safety_car",
    "5": "red_flag",
    "6": "vsc",
    "7": "vsc",
}
DERIVED_COLUMNS = {
    "QualifyingSegment",
    "QualifyingSegmentSource",
    "TrackCondition",
    "TrackConditionSource",
    "IsBasicValid",
    "IsValidForAnalysis",
    "IsPushLap",
    "ExclusionReason",
    "BestLapTimeInSegment",
    "LapTimeRatioToBest",
    "PushLapThreshold",
}


def validate_push_threshold(value: float) -> float:
    """O multiplicador precisa ser finito e incluir a melhor volta."""
    threshold = float(value)
    if not math.isfinite(threshold) or threshold < 1:
        raise ValueError("push-threshold deve ser finito e >= 1 (exemplo: 1.02)")
    return threshold


def _column(laps: pd.DataFrame, name: str) -> pd.Series:
    return laps[name] if name in laps else pd.Series(pd.NA, index=laps.index, dtype="object")


def _boolean(laps: pd.DataFrame, name: str) -> pd.Series:
    """Não converta strings desconhecidas/nulos em True ou False implicitamente."""
    return (
        _column(laps, name)
        .astype("string")
        .str.strip()
        .str.lower()
        .map({"true": True, "false": False})
        .astype("boolean")
    )


def _duration(laps: pd.DataFrame, name: str) -> pd.Series:
    values = _column(laps, name)
    if values.isna().all():
        return pd.Series(pd.NaT, index=laps.index, dtype="timedelta64[ns]")
    if not pd.api.types.is_timedelta64_dtype(values.dtype):
        raise ValueError(f"{name} deve conter durações Parquet; recebido {values.dtype}")
    return values


def _segment_intervals(metadata: dict) -> list[tuple[str, pd.Timedelta, pd.Timedelta]]:
    """Leia intervalos explícitos no mesmo relógio de LapStartTime, nunca os infira."""
    entries = metadata.get("qualifying_segments")
    if entries is None or entries == []:
        logger.warning(
            "No persisted qualifying segment boundaries; Q1/Q2/Q3 remain unknown. "
            "Persist qualifying_segments with segment/start/end in session time."
        )
        return []
    try:
        if not isinstance(entries, list):
            raise ValueError("qualifying_segments deve ser uma lista")
        intervals = []
        for entry in entries:
            segment = entry["segment"]
            if segment not in QUALIFYING_SEGMENTS:
                raise ValueError(f"Segmento desconhecido: {segment!r}")
            # Números não têm unidade explícita; aceite apenas durações textuais.
            if not all(isinstance(entry[field], str) for field in ("start", "end")):
                raise ValueError("start/end devem ser strings de duração, nunca horário UTC")
            start, end = pd.Timedelta(entry["start"]), pd.Timedelta(entry["end"])
            if pd.isna(start) or pd.isna(end) or start < pd.Timedelta(0) or end <= start:
                raise ValueError("Intervalo temporal inválido")
            intervals.append((segment, start, end))
        intervals.sort(key=lambda interval: interval[1])
        for previous, current in zip(intervals, intervals[1:], strict=False):
            if current[1] < previous[2] or current[0] < previous[0]:
                raise ValueError("Intervalos sobrepostos ou segmentos fora de ordem")
        return intervals
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        logger.warning("Invalid qualifying segment metadata; leaving all segments unknown: %s", exc)
        return []


def _assign_segments(laps: pd.DataFrame, metadata: dict) -> pd.Series:
    result = pd.Series(pd.NA, index=laps.index, dtype="string")
    # Em uma out lap, LapStartTime pode ser a entrada nos boxes no segmento anterior.
    # PitOutTime marca a saída real e evita atribuir uma out lap de Q2 a Q1.
    start = _duration(laps, "LapStartTime")
    anchor = _duration(laps, "PitOutTime").combine_first(start)
    end = _duration(laps, "Time")
    coherent = anchor.notna() & (end.isna() | end.ge(anchor))
    for segment, lower, upper in _segment_intervals(metadata):
        result.loc[coherent & anchor.ge(lower) & anchor.lt(upper)] = segment
    logger.info("Assigned qualifying segments: %s", result.value_counts().to_dict())
    if unknown := int(result.isna().sum()):
        logger.warning("Unable to determine qualifying segment for %s laps", unknown)
    return result


def _track_conditions(laps: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    compound = _column(laps, "Compound").astype("string").str.strip().str.upper()
    rainfall = _boolean(laps, "Rainfall")
    condition = pd.Series("UNKNOWN", index=laps.index, dtype="string")
    source = pd.Series("unknown", index=laps.index, dtype="string")
    # DRY é uma inferência pelo uso de slicks conhecidos, não medição de umidade.
    slick = compound.isin(DRY_COMPOUNDS)
    condition.loc[slick] = "DRY"
    source.loc[slick] = "slick_compound"
    source.loc[slick & rainfall.eq(False).fillna(False)] = "slick_compound;no_rainfall"
    wet = compound.isin(WET_COMPOUNDS)
    condition.loc[wet] = "WET"
    source.loc[wet] = "wet_compound"
    raining = rainfall.eq(True).fillna(False)
    condition.loc[raining] = "WET"
    source.loc[raining] = "rainfall"
    source.loc[raining & wet] = "wet_compound;rainfall"
    if unknown := int(condition.eq("UNKNOWN").sum()):
        logger.warning("Track condition unknown for %s laps", unknown)
    if inferred := int((slick & rainfall.isna()).sum()):
        logger.warning(
            "DRY inferred from known slick compounds without rainfall data: %s laps", inferred
        )
    return condition, source


def prepare_qualifying_laps(
    laps: pd.DataFrame,
    *,
    metadata: dict | None = None,
    push_threshold: float = PUSH_LAP_THRESHOLD,
) -> pd.DataFrame:
    """Preserve todas as linhas/colunas raw e acrescente decisões auditáveis de seleção.

    O chamador deve fornecer exclusivamente voltas de Q. Limites opcionais vêm de
    metadata['qualifying_segments']; sem eles, os segmentos permanecem nulos.
    IsValidForAnalysis exige validade básica, segmento conhecido e condição DRY.
    O ratio é calculado somente para essas candidatas; nas demais linhas é nulo.
    """
    threshold = validate_push_threshold(push_threshold)
    metadata = metadata or {}
    if metadata.get("session_type", "Q") != "Q":
        raise ValueError("Este processamento aceita exclusivamente a sessão Q")
    if collisions := DERIVED_COLUMNS.intersection(laps.columns):
        raise ValueError(f"Entrada já contém colunas derivadas: {sorted(collisions)}")
    if not laps.columns.is_unique:
        raise ValueError("O raw contém nomes de colunas duplicados")
    result = laps.copy().reset_index(drop=True)
    lap_time = _duration(result, "LapTime")
    segment = _assign_segments(result, metadata)
    result["QualifyingSegment"] = segment
    result["QualifyingSegmentSource"] = pd.Series("unknown", index=result.index, dtype="string")
    result.loc[segment.notna(), "QualifyingSegmentSource"] = "session_metadata"
    result["TrackCondition"], result["TrackConditionSource"] = _track_conditions(result)
    reasons = pd.Series("", index=result.index, dtype="string")

    def exclude(mask: pd.Series, reason: str) -> None:
        selected = mask.fillna(False)
        reasons.loc[selected] = reasons.loc[selected] + reason + ";"

    deleted, accurate = _boolean(result, "Deleted"), _boolean(result, "IsAccurate")
    exclude(deleted.eq(True), "deleted")
    exclude(deleted.isna(), "unknown_deleted_status")
    exclude(accurate.eq(False), "inaccurate")
    exclude(accurate.isna(), "unknown_accuracy")
    for column, reason, missing_reason in (
        ("PitInTime", "in_lap", "missing_pit_in_data"),
        ("PitOutTime", "out_lap", "missing_pit_out_data"),
    ):
        if column not in result:
            exclude(pd.Series(True, index=result.index), missing_reason)
        else:
            exclude(_duration(result, column).notna(), reason)
    exclude(lap_time.isna(), "missing_lap_time")
    exclude(lap_time.le(pd.Timedelta(0)), "nonpositive_lap_time")
    exclude(_boolean(result, "FastF1Generated").eq(True), "generated_lap")
    driver = _column(result, "DriverNumber").astype("string").str.strip().replace("", pd.NA)
    abbreviation = _column(result, "Driver").astype("string").str.strip().replace("", pd.NA)
    driver = driver.fillna(abbreviation)
    exclude(driver.isna(), "missing_driver")

    status = _column(result, "TrackStatus").astype("string").str.strip()
    unknown_status = ~status.str.fullmatch("[124567]+", na=False)
    exclude(unknown_status, "unknown_track_status")
    if unknown := int(unknown_status.sum()):
        logger.warning("Unknown or missing TrackStatus for %s laps", unknown)
    for reason in dict.fromkeys(TRACK_STATUS_REASONS.values()):
        codes = "".join(code for code, item in TRACK_STATUS_REASONS.items() if item == reason)
        exclude(status.str.contains(f"[{codes}]", na=False), reason)
    result["IsBasicValid"] = reasons.eq("").astype(bool)
    exclude(segment.isna(), "unknown_qualifying_segment")
    exclude(result["TrackCondition"].eq("WET"), "wet_track")
    exclude(result["TrackCondition"].eq("UNKNOWN"), "unknown_track_condition")
    result["ExclusionReason"] = reasons.str.rstrip(";")
    valid = result["IsValidForAnalysis"] = reasons.eq("").astype(bool)

    # O grupo nunca inclui voltas deletadas, bandeiras, boxes ou condição incerta.
    best = lap_time.where(valid).groupby([driver, segment], dropna=True).transform("min")
    result["BestLapTimeInSegment"] = best
    ratio = result["LapTimeRatioToBest"] = (lap_time.where(valid) / best).astype("Float64")
    result["PushLapThreshold"] = threshold
    result["IsPushLap"] = (valid & ratio.le(threshold).fillna(False)).astype(bool)

    # Checks locais de coerência; sem framework de validação ou testes automatizados.
    if (ratio.dropna() < 1 - 1e-9).any():
        raise ValueError("LapTimeRatioToBest < 1 em uma volta candidata")
    push = result["IsPushLap"]
    if (push & (~valid | segment.isna() | result["TrackCondition"].ne("DRY"))).any():
        raise ValueError("Push lap sem validade, segmento ou condição seca")
    if (valid & (best.isna() | ratio.isna())).any():
        raise ValueError("Volta candidata sem melhor volta ou ratio")
    if len(result) != len(laps):
        raise ValueError("O processamento alterou a quantidade de voltas")
    logger.info(
        "%s laps valid for analysis; %s push laps selected", int(valid.sum()), int(push.sum())
    )
    return result


def qualifying_summary(laps: pd.DataFrame) -> dict:
    """Resuma o arquivo efetivamente produzido ou reutilizado."""
    valid = int(laps["IsValidForAnalysis"].sum())
    reasons = Counter(
        reason for text in laps["ExclusionReason"].dropna() for reason in text.split(";") if reason
    )
    return {
        "raw_laps": len(laps),
        "basic_valid_laps": int(laps["IsBasicValid"].sum()),
        "valid_laps": valid,
        "invalid_laps": len(laps) - valid,
        "push_laps": int(laps["IsPushLap"].sum()),
        "segments": {
            **{
                segment: int(laps["QualifyingSegment"].eq(segment).sum())
                for segment in QUALIFYING_SEGMENTS
            },
            "UNKNOWN": int(laps["QualifyingSegment"].isna().sum()),
        },
        "conditions": {
            condition: int(laps["TrackCondition"].eq(condition).sum())
            for condition in ("DRY", "WET", "UNKNOWN")
        },
        "exclusion_reasons": dict(reasons),
        "push_threshold": float(laps["PushLapThreshold"].iloc[0]) if len(laps) else None,
    }


def processed_qualifying_path(key: SessionKey, settings: Settings) -> Path:
    if key.session != "Q":
        raise ValueError("Este processamento aceita exclusivamente a sessão Q")
    return (
        settings.data_dir / "processed" / "laps" / key.partition / "Q" / "qualifying_laps.parquet"
    )


def available_qualifying_rounds(season: int, settings: Settings) -> list[int]:
    """Descubra somente Parquets locais de Q, sem consultar o calendário."""
    root = settings.raw_data_dir / "laps" / f"season={season}"
    rounds = []
    for path in root.glob("round=*/Q/laps.parquet"):
        value = path.parent.parent.name.removeprefix("round=")
        if value.isdecimal() and int(value) > 0 and str(int(value)) == value and path.is_file():
            rounds.append(int(value))
        else:
            logger.warning("Ignoring noncanonical raw partition: %s", path)
    return sorted(rounds)


def process_qualifying_event(
    season: int,
    round_number: int,
    *,
    push_threshold: float = PUSH_LAP_THRESHOLD,
    force: bool = False,
    settings: Settings | None = None,
) -> dict:
    """Leia apenas raw local e escreva apenas o Parquet em processed, atomicamente."""
    threshold = validate_push_threshold(push_threshold)
    settings = settings or Settings()
    key = SessionKey(season, round_number, "Q")
    output = processed_qualifying_path(key, settings)
    logger.info("Processing %s round %s qualifying laps", season, round_number)
    if output.is_file() and not force:
        logger.info("Processed qualifying laps already exist. Skipping: %s", output)
        summary = qualifying_summary(pd.read_parquet(output, engine="pyarrow"))
        if summary["push_threshold"] not in (None, threshold):
            logger.warning(
                "Existing threshold=%s; use --force to apply %s",
                summary["push_threshold"],
                threshold,
            )
        status = "skipped"
    else:
        source = laps_path(key, settings)
        laps = pd.read_parquet(source, engine="pyarrow")
        logger.info("Loaded %s raw laps from %s", len(laps), source)
        path = session_path(key, settings)
        metadata = read_json(path) if path.is_file() else {}
        for field, expected in (("season", season), ("round", round_number), ("session_type", "Q")):
            if metadata.get(field, expected) != expected:
                raise ValueError(f"Metadados de sessão incompatíveis: {field}")
        processed = prepare_qualifying_laps(laps, metadata=metadata, push_threshold=threshold)
        write_parquet(processed, output, force=force)
        logger.info("Saved qualifying_laps.parquet: %s", output)
        summary = qualifying_summary(processed)
        status = "success"
    logger.info(
        "Qualifying summary season=%s round=%s status=%s: %s", season, round_number, status, summary
    )
    return {
        "season": season,
        "round": round_number,
        "status": status,
        "path": str(output),
        **summary,
    }
