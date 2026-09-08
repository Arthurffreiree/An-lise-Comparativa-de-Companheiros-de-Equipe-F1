"""Marcadores de circuito fornecidos pela API pública FastF1."""

import logging
from pathlib import Path

import pandas as pd
from fastf1.core import Session
from fastf1.exceptions import DataNotLoadedError

from f1_analysis.collection.session_collector import key_from_session
from f1_analysis.config.settings import Settings
from f1_analysis.utils.paths import circuit_path
from f1_analysis.utils.storage import write_parquet

logger = logging.getLogger(__name__)


def corner_distance_coverage(corners: pd.DataFrame) -> dict:
    """Conte distâncias numéricas, finitas e não negativas em todas as curvas."""
    total, valid = len(corners), 0
    if "Distance" in corners:
        distances = pd.to_numeric(corners["Distance"], errors="coerce")
        valid = int((distances.ge(0) & distances.lt(float("inf"))).sum())
    return {
        "total": total,
        "valid": valid,
        "percent": 100.0 * valid / total if total else 0.0,
        "complete": total > 0 and valid == total,
    }


def circuit_distance_coverage(path: Path) -> dict:
    """Leia a cobertura do pequeno arquivo de circuito, ou retorne contagens zero."""
    corners = pd.read_parquet(path, engine="pyarrow") if path.is_file() else pd.DataFrame()
    return corner_distance_coverage(corners)


def circuit_artifact_is_complete(path: Path) -> bool:
    """Exija Distance válido em todas as curvas de um circuito não vazio."""
    return circuit_distance_coverage(path)["complete"]


def has_loaded_circuit_telemetry(session: Session) -> bool:
    """Verifique fluxos carregados de carro e posição para um mesmo piloto.

    Isso permite tentar obter as distâncias, mas o resultado do FastF1 ainda
    precisa ser validado antes de substituir um circuito incompleto.
    """
    try:
        car_data, pos_data = session.car_data, session.pos_data
    except DataNotLoadedError:
        return False
    return any(
        not car_data[driver].empty and not pos_data[driver].empty
        for driver in car_data.keys() & pos_data.keys()
    )


def collect_circuit(
    session: Session, *, force: bool = False, settings: Settings | None = None
) -> Path:
    """Preserve corners e complete Distance automaticamente quando possível."""
    settings = settings or Settings()
    path = circuit_path(key_from_session(session), settings)
    existing = circuit_distance_coverage(path) if path.is_file() else None
    refresh_incomplete = existing is not None and not force
    if refresh_incomplete:
        if existing["complete"]:
            logger.info("Circuit artifact already complete. Skipping: %s", path)
            return path
        logger.info(
            "Existing circuit artifact is incomplete: %s/%s valid distances (%.2f%%): %s",
            existing["valid"],
            existing["total"],
            existing["percent"],
            path,
        )
        if not has_loaded_circuit_telemetry(session):
            logger.warning(
                "Circuit artifact is incomplete; Distance cannot be resolved with the "
                "currently loaded telemetry. Keeping existing file: %s",
                path,
            )
            return path
        logger.info("Telemetry is available; attempting to regenerate incomplete circuit: %s", path)

    info = session.get_circuit_info()
    if info is None or info.corners.empty:
        raise ValueError("Circuit information unavailable")
    candidate = corner_distance_coverage(info.corners)
    logger.info(
        "Collected circuit distance coverage: %s/%s (%.2f%%): %s",
        candidate["valid"],
        candidate["total"],
        candidate["percent"],
        path,
    )
    if not candidate["complete"]:
        logger.warning("Circuit remains incomplete; some corners lack valid Distance: %s", path)
    if existing is not None:
        if (
            candidate["total"] < existing["total"]
            or candidate["valid"] < existing["valid"]
            or candidate["percent"] < existing["percent"]
        ):
            logger.warning(
                "Keeping existing circuit: coverage would decrease from %s/%s (%.2f%%) "
                "to %s/%s (%.2f%%), or corners would be removed. force=%s: %s",
                existing["valid"],
                existing["total"],
                existing["percent"],
                candidate["valid"],
                candidate["total"],
                candidate["percent"],
                force,
                path,
            )
            return path
    if refresh_incomplete and candidate["valid"] == existing["valid"]:
        logger.info(
            "Keeping existing circuit artifact; distance coverage did not improve: %s", path
        )
        return path
    # A substituição automática é restrita a este arquivo, sem force global.
    write_parquet(info.corners, path, force=force or refresh_incomplete)
    logger.info("Saved %s circuit markers: %s", len(info.corners), path)
    return path
