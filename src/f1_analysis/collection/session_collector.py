"""Acesso à API pública FastF1 e persistência dos metadados disponíveis."""

import logging
from datetime import UTC, datetime
from pathlib import Path

import fastf1
from fastf1.core import Session

from f1_analysis.config.settings import Settings
from f1_analysis.utils.paths import SessionKey, normalize_session, session_path
from f1_analysis.utils.storage import should_skip, write_json

logger = logging.getLogger(__name__)


def configure_cache(settings: Settings) -> None:
    """Ative o cache oficial, separado do dataset persistente."""
    settings.ensure_directories()
    fastf1.Cache.enable_cache(str(settings.fastf1_cache_dir))


def load_session(
    year: int,
    event: int | str,
    session_type: str = "Q",
    *,
    telemetry: bool = False,
    settings: Settings | None = None,
) -> Session:
    """Localize por round/nome e carregue voltas sem telemetria por padrão."""
    settings = settings or Settings()
    session_type = normalize_session(session_type)
    try:
        configure_cache(settings)
        logger.info("Loading season=%s event=%s session=%s", year, event, session_type)
        session = fastf1.get_session(year, event, session_type)
        # Mensagens preservam informações de voltas deletadas; clima fica fora desta etapa.
        session.load(laps=True, telemetry=telemetry, weather=False, messages=True)
        logger.info("Session loaded successfully: %s", session)
        return session
    except Exception:
        logger.exception(
            "season=%s event=%s session=%s operation=load_session failed", year, event, session_type
        )
        raise


def key_from_session(session: Session) -> SessionKey:
    return SessionKey(int(session.event.year), int(session.event["RoundNumber"]), session.name)


def collect_session_metadata(
    session: Session, *, force: bool = False, settings: Settings | None = None
) -> Path:
    """Grave valores reais; campos não fornecidos permanecem null."""
    settings = settings or Settings()
    key = key_from_session(session)
    path = session_path(key, settings)
    if should_skip(path, force):
        return path
    event = session.event
    info = session.session_info or {}
    circuit = (info.get("Meeting") or {}).get("Circuit") or {}
    metadata = {
        "season": key.season,
        "round": key.round,
        "event_name": event.get("EventName"),
        "official_event_name": event.get("OfficialEventName"),
        "circuit": circuit.get("ShortName"),
        "circuit_key": circuit.get("Key"),
        "country": event.get("Country"),
        "location": event.get("Location"),
        "session_type": key.session,
        "session_name": session.name,
        "session_date": session.date,
        "collected_at": datetime.now(UTC),
        "source": "FastF1",
        "fastf1_version": fastf1.__version__,
    }
    write_json(metadata, path, force=force)
    logger.info("Saved session metadata: %s", path)
    return path
