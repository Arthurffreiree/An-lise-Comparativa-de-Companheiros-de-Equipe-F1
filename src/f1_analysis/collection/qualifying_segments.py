"""Limites temporais de Q compatíveis com o FastF1 3.8.3 e com o raw local."""

import logging
from datetime import timedelta

import pandas as pd
from fastf1.core import Session
from fastf1.exceptions import DataNotLoadedError

logger = logging.getLogger(__name__)


def has_qualifying_segments(metadata: dict) -> bool:
    """Considere pronto apenas um conjunto não vazio de intervalos auditáveis."""
    if metadata.get("qualifying_segments_source") not in ("timing_split_times", "session_status"):
        return False
    entries = metadata.get("qualifying_segments")
    if not isinstance(entries, list) or not entries:
        return False
    previous_end, previous_segment = pd.Timedelta(0), "Q1"
    try:
        for entry in entries:
            segment = entry["segment"]
            if segment not in ("Q1", "Q2", "Q3") or segment < previous_segment:
                return False
            if not all(isinstance(entry[field], str) for field in ("start", "end")):
                return False
            start, end = pd.Timedelta(entry["start"]), pd.Timedelta(entry["end"])
            if pd.isna(start) or pd.isna(end) or start < previous_end or end <= start:
                return False
            previous_end, previous_segment = end, segment
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
    return True


def _timing_starts(session: Session, last_time: pd.Timedelta) -> list[pd.Timedelta]:
    """Único acesso privado ao FastF1, conferido em core.py/_api.py da versão 3.8.3.

    O parser usa o contador de BestLapTimes para cortes aproximados de Q2/Q3;
    Q1 começa convencionalmente em zero. Um dia é a sentinela de segmento
    ausente, não sua duração. Preserve a posição dos rótulos; nunca comprima
    lacunas internas. Revisar este adaptador ao atualizar o FastF1.
    """
    values = getattr(session, "_session_split_times", None)
    if values is None or (isinstance(values, (list, tuple)) and not values):
        return []
    try:
        if not isinstance(values, (list, tuple)) or not 1 <= len(values) <= 3:
            raise ValueError("unexpected timing split structure")
        starts = []
        missing = False
        for value in values:
            if not isinstance(value, (timedelta, pd.Timedelta)) or pd.isna(value):
                raise ValueError("invalid timing duration")
            time = pd.Timedelta(value)
            if time == pd.Timedelta(days=1):
                missing = True
                continue
            if missing or time < pd.Timedelta(0) or time >= last_time:
                raise ValueError("missing or out-of-range timing split")
            if starts and time <= starts[-1]:
                raise ValueError("unordered timing splits")
            starts.append(time)
        return starts
    except (TypeError, ValueError, OverflowError) as exc:
        logger.warning("Invalid FastF1 timing split data: %s", exc)
        return []


def _status_starts(status: pd.DataFrame) -> list[pd.Timedelta]:
    """Fallback de split_qualifying_sessions, recusando transições ambíguas."""
    starts = []
    running = suspended = False
    for time, state in status.itertuples(index=False, name=None):
        if state == "Started":
            if not suspended:
                if running:
                    raise ValueError("Started repeated without a segment ending")
                starts.append(time)
                running = True
            suspended = False
        elif state == "Aborted":
            if not running:
                raise ValueError("Aborted without a known segment start")
            suspended = True
        elif state == "Finished":
            if not running:
                raise ValueError("Finished without a known segment start")
            # Aborted -> Finished -> Started é um novo segmento, não um restart.
            running = suspended = False
    if not 1 <= len(starts) <= 3:
        raise ValueError("session status does not identify one to three segments")
    return starts


def extract_qualifying_segments(session: Session) -> dict:
    """Exporte cortes [start, end) no relógio da sessão, sem carregar outros dados.

    Prefira o timing; use Started/Aborted/Finished como fallback. Como no FastF1,
    cada corte termina no seguinte e o último no fim observado do status. Uma
    suspensão fica dentro do mesmo intervalo. Sem um encerramento observável,
    não certifique limites de uma sessão possivelmente ainda em andamento.
    """
    if session.name not in ("Q", "Qualifying"):
        return {}
    result = {"qualifying_segments": [], "qualifying_segments_source": "unavailable"}
    try:
        status = session.session_status
        if not isinstance(status, pd.DataFrame) or status.empty:
            raise ValueError("session status is unavailable")
        status = status.loc[:, ["Time", "Status"]]
        times = status["Time"]
        if (
            not pd.api.types.is_timedelta64_dtype(times.dtype)
            or times.isna().any()
            or (times < pd.Timedelta(0)).any()
            or not times.is_monotonic_increasing
        ):
            raise ValueError("invalid session status clock")
        known = {"Inactive", "Started", "Aborted", "Finished", "Finalised", "Ends"}
        if not status["Status"].isin(known).all() or not status["Status"].eq("Started").any():
            raise ValueError("unknown session status or missing Started")
        result["session_status"] = [
            {"time": str(time), "status": state}
            for time, state in status.itertuples(index=False, name=None)
        ]
        if status["Status"].iloc[-1] not in ("Finished", "Finalised", "Ends", "Aborted"):
            raise ValueError("no observed closing status; session may be incomplete")
        last_time = times.iloc[-1]
        starts = _timing_starts(session, last_time)
        try:
            status_starts = _status_starts(status)
        except ValueError as exc:
            # Timing pode identificar rótulos mesmo quando faltam transições de status.
            logger.warning("Session status cannot independently label segments: %s", exc)
            status_starts = []
        if starts and len(starts) < len(status_starts):
            logger.warning("Timing data misses segments observed in session status")
            starts = []
        source = "timing_split_times"
        if starts:
            logger.info("Extracting qualifying segments from timing data")
        else:
            logger.warning("Timing split data unavailable; falling back to session status")
            if not status_starts:
                raise ValueError("neither timing nor session status identifies segments")
            starts = status_starts
            source = "session_status"
        boundaries = [*starts, last_time]
        segments = [
            {"segment": f"Q{index}", "start": str(start), "end": str(end)}
            for index, (start, end) in enumerate(
                zip(boundaries, boundaries[1:], strict=False), start=1
            )
        ]
        candidate = {"qualifying_segments": segments, "qualifying_segments_source": source}
        if not has_qualifying_segments(candidate):
            raise ValueError("nonpositive or overlapping qualifying intervals")
        result.update(candidate)
        for entry in segments:
            logger.info("%s: %s -> %s", entry["segment"], entry["start"], entry["end"])
    except (
        AttributeError,
        DataNotLoadedError,
        KeyError,
        TypeError,
        ValueError,
        OverflowError,
    ) as exc:
        logger.warning("Unable to determine qualifying segments reliably: %s", exc)
    return result
