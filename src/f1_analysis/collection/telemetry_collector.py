"""Telemetria por volta em amostras originais de carro e posição."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from fastf1.core import Lap, Session

from f1_analysis.collection.session_collector import key_from_session
from f1_analysis.config.settings import Settings
from f1_analysis.utils.paths import SessionKey, driver_identifier, telemetry_path
from f1_analysis.utils.storage import should_skip, write_parquet

logger = logging.getLogger(__name__)


@dataclass
class TelemetryReport:
    """Arquivos persistidos/ignorados e falhas de cada piloto, volta ou canal."""

    saved: list[Path] = field(default_factory=list)
    skipped: list[Path] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)


def select_driver_laps(laps: pd.DataFrame, drivers: Sequence[str] | None) -> pd.DataFrame:
    """Selecione apenas identidades solicitadas, sem filtros de qualidade de volta."""
    if drivers is None:
        return laps
    requested = {driver_identifier(driver) for driver in drivers}
    return laps.loc[laps["Driver"].isin(requested) | laps["DriverNumber"].isin(requested)]


def missing_drivers(laps: pd.DataFrame, drivers: Sequence[str] | None) -> list[str]:
    if drivers is None:
        return []
    available = set(laps["Driver"].dropna()) | set(laps["DriverNumber"].dropna())
    return sorted({driver_identifier(driver) for driver in drivers} - available)


def lap_identity(lap: pd.Series) -> tuple[str, int]:
    """Use sigla quando fornecida ou número do piloto, sem inventar voltas."""
    driver = lap.get("Driver")
    if pd.isna(driver) or not driver:
        driver = lap["DriverNumber"]
    number = lap["LapNumber"]
    if pd.isna(number) or float(number) != int(number) or int(number) < 1:
        raise ValueError(f"Invalid LapNumber: {number}")
    return driver_identifier(driver), int(number)


def telemetry_is_complete(
    laps: pd.DataFrame, key: SessionKey, drivers: Sequence[str] | None, settings: Settings
) -> bool:
    """Verifique arquivos de todas as voltas solicitadas antes de acessar a API."""
    if missing_drivers(laps, drivers):
        return False
    selected = select_driver_laps(laps, drivers)
    if selected.empty:
        return False
    for _, lap in selected.iterrows():
        try:
            driver, number = lap_identity(lap)
        except (ValueError, KeyError):
            return False
        if not telemetry_path(key, driver, number, settings).is_file():
            return False
    return True


def raw_lap_telemetry(lap: Lap) -> tuple[pd.DataFrame, list[dict]]:
    """Empilhe fluxos sem alinhar/preencher canais; Distance só no fluxo car."""
    frames = []
    failures = []
    for stream, getter in (("car", lap.get_car_data), ("pos", lap.get_pos_data)):
        try:
            data = getter(pad=0, interpolate_edges=False)
            if data.empty:
                raise ValueError(f"{stream} telemetry unavailable")
            if stream == "car" and "Distance" not in data:
                data = data.add_distance()
            frame = pd.DataFrame(data).copy()
            frame["DataStream"] = stream
            frames.append(frame)
        except Exception as exc:
            failures.append({"stream": stream, "error": f"{type(exc).__name__}: {exc}"})
    if not frames:
        return pd.DataFrame(), failures
    # concat conserva timestamps até quando os dois fluxos têm a mesma Date.
    result = pd.concat(frames, ignore_index=True, sort=False)
    if "Date" in result:
        result = result.sort_values("Date", kind="stable").reset_index(drop=True)
    return result, failures


def collect_telemetry(
    session: Session,
    drivers: Sequence[str] | None = None,
    *,
    force: bool = False,
    settings: Settings | None = None,
) -> TelemetryReport:
    """Colete voltas disponíveis; sem drivers, esta chamada explícita coleta todos.

    A sessão precisa ter sido carregada com telemetry=True. Falhas individuais
    são retornadas e registradas, permitindo continuar as demais voltas.
    """
    settings = settings or Settings()
    key = key_from_session(session)
    report = TelemetryReport()

    def record(error: str, **context: object) -> None:
        failure = {
            "season": key.season,
            "round": key.round,
            "session": key.session,
            "operation": "telemetry",
            "error": error,
            **context,
        }
        report.failures.append(failure)
        logger.warning("Telemetry unavailable: %s", failure)

    for driver in missing_drivers(session.laps, drivers):
        record("Driver has no laps in this session", driver=driver)
    selected = select_driver_laps(session.laps, drivers)
    if selected.empty:
        record("No laps available for requested telemetry")
    for _, lap in selected.iterlaps():
        driver, number = None, None
        try:
            driver, number = lap_identity(lap)
            path = telemetry_path(key, driver, number, settings)
            if should_skip(path, force):
                report.skipped.append(path)
                continue
            logger.info("Collecting telemetry for %s lap %s", driver, number)
            data, failures = raw_lap_telemetry(lap)
            for failure in failures:
                record(failure["error"], driver=driver, lap=number, stream=failure["stream"])
            if data.empty:
                continue
            for column, value in {
                "Season": key.season,
                "Round": key.round,
                "Session": key.session,
                "Driver": driver,
                "LapNumber": number,
            }.items():
                data[column] = value
            write_parquet(data, path, force=force)
            report.saved.append(path)
        except Exception as exc:
            record(f"{type(exc).__name__}: {exc}", driver=driver, lap=number)
    logger.info(
        "Telemetry: saved=%s skipped=%s failures=%s",
        len(report.saved),
        len(report.skipped),
        len(report.failures),
    )
    return report
