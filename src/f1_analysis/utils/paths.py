"""Identidades canônicas e caminhos sem colisão entre sessões."""

import re
from dataclasses import dataclass
from pathlib import Path

from f1_analysis.config.settings import Settings

SESSION_ALIASES = {
    "FP1": "FP1",
    "PRACTICE 1": "FP1",
    "FP2": "FP2",
    "PRACTICE 2": "FP2",
    "FP3": "FP3",
    "PRACTICE 3": "FP3",
    "Q": "Q",
    "QUALIFYING": "Q",
    "S": "S",
    "SPRINT": "S",
    "R": "R",
    "RACE": "R",
    "SQ": "SQ",
    "SPRINT QUALIFYING": "SQ",
    "SS": "SS",
    "SPRINT SHOOTOUT": "SS",
}


def normalize_session(value: str) -> str:
    """Converta os nomes públicos do FastF1 para um identificador de diretório."""
    try:
        return SESSION_ALIASES[value.strip().upper()]
    except KeyError as exc:
        raise ValueError(f"Sessão inválida: {value!r}") from exc


def driver_identifier(value: str) -> str:
    """Aceite siglas e números sem permitir componentes arbitrários de caminho."""
    value = str(value).strip().upper()
    if not re.fullmatch(r"[A-Z]{3}|[0-9]{1,3}", value):
        raise ValueError(f"Piloto inválido: {value!r}; use a sigla ou o número")
    return value


@dataclass(frozen=True)
class SessionKey:
    """Identidade persistente de uma sessão de um GP (testes não incluídos)."""

    season: int
    round: int
    session: str

    def __post_init__(self) -> None:
        if self.season < 1950 or self.round < 1:
            raise ValueError("Temporada deve ser >= 1950 e round deve ser positivo")
        object.__setattr__(self, "session", normalize_session(self.session))

    @property
    def id(self) -> str:
        return f"{self.season}/{self.round}/{self.session}"

    @property
    def partition(self) -> Path:
        return Path(f"season={self.season}") / f"round={self.round}"


def session_path(key: SessionKey, settings: Settings) -> Path:
    return settings.raw_data_dir / "sessions" / key.partition / key.session / "session.json"


def laps_path(key: SessionKey, settings: Settings) -> Path:
    return settings.raw_data_dir / "laps" / key.partition / key.session / "laps.parquet"


def telemetry_dir(key: SessionKey, settings: Settings) -> Path:
    return settings.raw_data_dir / "telemetry" / key.partition / key.session


def telemetry_path(key: SessionKey, driver: str, lap: int, settings: Settings) -> Path:
    if lap < 1 or int(lap) != lap:
        raise ValueError("Número de volta deve ser inteiro positivo")
    return telemetry_dir(key, settings) / driver_identifier(driver) / f"lap={int(lap)}.parquet"


def circuit_path(key: SessionKey, settings: Settings) -> Path:
    return settings.raw_data_dir / "circuits" / key.partition / "circuit.parquet"
