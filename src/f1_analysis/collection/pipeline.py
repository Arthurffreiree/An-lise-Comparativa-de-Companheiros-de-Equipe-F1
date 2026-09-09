"""Orquestração sequencial com recuperação por sessão, operação e volta."""

import logging
from collections.abc import Sequence

import fastf1
import pandas as pd

from f1_analysis.collection.circuit_collector import circuit_artifact_is_complete, collect_circuit
from f1_analysis.collection.lap_collector import collect_laps
from f1_analysis.collection.manifest import find_local_key, record_attempt, utc_now
from f1_analysis.collection.qualifying_segments import has_qualifying_segments
from f1_analysis.collection.session_collector import (
    collect_session_metadata,
    configure_cache,
    key_from_session,
    load_session,
)
from f1_analysis.collection.telemetry_collector import collect_telemetry, telemetry_is_complete
from f1_analysis.config.settings import Settings
from f1_analysis.utils.paths import (
    SessionKey,
    circuit_path,
    laps_path,
    normalize_session,
    session_path,
)
from f1_analysis.utils.storage import read_json

logger = logging.getLogger(__name__)


def local_outputs_complete(
    key: SessionKey, settings: Settings, telemetry: bool, drivers: Sequence[str] | None
) -> bool:
    """Permita skip quando não há arquivos pendentes nem circuito a completar nesta carga."""
    if not all(
        path.is_file()
        for path in (
            session_path(key, settings),
            laps_path(key, settings),
            circuit_path(key, settings),
        )
    ):
        return False
    if key.session == "Q" and not has_qualifying_segments(read_json(session_path(key, settings))):
        logger.info(
            "Qualifying boundaries missing or invalid; loading laps/status to enrich metadata"
        )
        return False
    if not circuit_artifact_is_complete(circuit_path(key, settings)):
        if telemetry:
            logger.info(
                "Circuit artifact has incomplete Distance coverage; loading session with "
                "telemetry to attempt regeneration: %s",
                circuit_path(key, settings),
            )
            return False
        logger.warning(
            "Circuit artifact is incomplete; this request does not load telemetry. "
            "Keeping existing file: %s",
            circuit_path(key, settings),
        )
    if not telemetry:
        return True
    laps = pd.read_parquet(laps_path(key, settings), engine="pyarrow")
    return telemetry_is_complete(laps, key, drivers, settings)


def collect_event(
    season: int,
    event: int | str,
    session_type: str = "Q",
    *,
    telemetry: bool = False,
    drivers: Sequence[str] | None = None,
    force: bool = False,
    settings: Settings | None = None,
) -> dict:
    """Colete um GP; devolva um resumo e registre falhas sem derrubar o lote."""
    settings = settings or Settings()
    session_type = normalize_session(session_type)
    if drivers is not None and not telemetry:
        raise ValueError("drivers requer telemetry=True")
    attempt = {
        "season": season,
        "round": event if isinstance(event, int) else None,
        "event": event,
        "session": session_type,
        "started_at": utc_now(),
        "telemetry_requested": telemetry,
        "drivers": list(drivers) if drivers else None,
        "force": force,
        "status": "failed",
        "failures": [],
    }
    key, metadata = None, None
    operation = "prepare"

    def failure(exc: Exception, operation: str) -> None:
        detail = {
            "season": season,
            "round": attempt["round"],
            "event": event,
            "session": session_type,
            "operation": operation,
            "error": f"{type(exc).__name__}: {exc}",
        }
        attempt["failures"].append(detail)
        logger.error("Collection failed: %s", detail, exc_info=True)

    try:
        configure_cache(settings)
        key = find_local_key(season, event, session_type, settings)
        if key:
            attempt["round"] = key.round
        if key and not force and local_outputs_complete(key, settings, telemetry, drivers):
            metadata = read_json(session_path(key, settings))
            logger.info(
                "%s round %s %s already collected. Skipping.", key.season, key.round, key.session
            )
            attempt["status"] = "skipped"
        else:
            operation = "load_session"
            session = load_session(
                season, event, session_type, telemetry=telemetry, settings=settings
            )
            key = key_from_session(session)
            attempt["round"] = key.round
            for operation, collector in (
                ("session", collect_session_metadata),
                ("laps", collect_laps),
                ("circuit", collect_circuit),
            ):
                try:
                    collector(session, force=force, settings=settings)
                except Exception as exc:
                    failure(exc, operation)
            if session_path(key, settings).is_file():
                metadata = read_json(session_path(key, settings))
            if telemetry:
                operation = "telemetry"
                try:
                    report = collect_telemetry(session, drivers, force=force, settings=settings)
                    attempt["telemetry_saved"] = len(report.saved)
                    attempt["telemetry_skipped"] = len(report.skipped)
                    attempt["failures"].extend(report.failures)
                except Exception as exc:
                    failure(exc, operation)
            attempt["status"] = "partial" if attempt["failures"] else "success"
    except Exception as exc:
        failure(exc, operation)
    attempt["finished_at"] = utc_now()
    # Não continue silenciosamente se o registro de auditoria não puder ser salvo.
    record_attempt(settings, attempt, key, metadata)
    return attempt


def collect_season(
    season: int,
    session_type: str = "Q",
    *,
    telemetry: bool = False,
    drivers: Sequence[str] | None = None,
    force: bool = False,
    settings: Settings | None = None,
) -> list[dict]:
    """Use o calendário FastF1, excluindo testes; continue após falhas de cada GP."""
    settings = settings or Settings()
    session_type = normalize_session(session_type)
    configure_cache(settings)
    try:
        schedule = fastf1.get_event_schedule(season, include_testing=False)
        rounds = [int(number) for number in schedule["RoundNumber"] if int(number) > 0]
        if not rounds:
            raise ValueError("Season schedule contains no Grands Prix")
    except Exception as exc:
        logger.exception("season=%s session=%s operation=schedule failed", season, session_type)
        attempt = {
            "season": season,
            "round": None,
            "event": "--all",
            "session": session_type,
            "started_at": utc_now(),
            "finished_at": utc_now(),
            "status": "failed",
            "failures": [
                {
                    "season": season,
                    "round": None,
                    "session": session_type,
                    "operation": "schedule",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            ],
        }
        record_attempt(settings, attempt, None)
        return [attempt]
    return [
        collect_event(
            season,
            number,
            session_type,
            telemetry=telemetry,
            drivers=drivers,
            force=force,
            settings=settings,
        )
        for number in rounds
    ]
