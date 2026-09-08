"""Logging no terminal e arquivo, sem duplicar handlers em reexecuções."""

import logging
from logging.handlers import RotatingFileHandler

from f1_analysis.config.settings import Settings


def configure_logging(settings: Settings) -> None:
    """Configure os logs do projeto e capture também os logs do FastF1."""
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("[%(levelname)s] %(asctime)s %(name)s: %(message)s")
    console = logging.StreamHandler()
    logfile = RotatingFileHandler(
        settings.log_dir / "collection.log", maxBytes=5_000_000, backupCount=3, encoding="utf-8"
    )
    for name in ("f1_analysis", "fastf1"):
        logger = logging.getLogger(name)
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            handler.close()
        logger.setLevel(logging.INFO)
        logger.propagate = False
        for handler in (console, logfile):
            handler.setFormatter(formatter)
            logger.addHandler(handler)
