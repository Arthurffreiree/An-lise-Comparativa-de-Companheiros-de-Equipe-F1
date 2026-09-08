"""Persistência de todas as voltas e colunas fornecidas pelo FastF1."""

import logging
from pathlib import Path

from fastf1.core import Session

from f1_analysis.collection.session_collector import key_from_session
from f1_analysis.config.settings import Settings
from f1_analysis.utils.paths import laps_path
from f1_analysis.utils.storage import should_skip, write_parquet

logger = logging.getLogger(__name__)


def collect_laps(
    session: Session, *, force: bool = False, settings: Settings | None = None
) -> Path:
    """Não aplique filtros; um resultado vazio é uma falha recuperável."""
    settings = settings or Settings()
    path = laps_path(key_from_session(session), settings)
    if should_skip(path, force):
        return path
    laps = session.laps
    if laps.empty:
        raise ValueError("Session has no available laps")
    write_parquet(laps, path, force=force)
    logger.info("Saved %s laps: %s", len(laps), path)
    return path
