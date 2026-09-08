"""Diretórios centralizados; importar este módulo não escreve no disco."""

import os
from dataclasses import dataclass
from pathlib import Path


def find_project_root() -> Path:
    """Use a raiz explícita, o checkout src ou o diretório de execução instalado."""
    if value := os.environ.get("F1_ANALYSIS_ROOT"):
        return Path(value).expanduser().resolve()
    checkout = Path(__file__).resolve().parents[3]
    if (checkout / "pyproject.toml").is_file():
        return checkout
    return Path.cwd().resolve()


PROJECT_ROOT = find_project_root()
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
FEATURES_DATA_DIR = DATA_DIR / "features"
FASTF1_CACHE_DIR = DATA_DIR / "cache" / "fastf1"
LOG_DIR = PROJECT_ROOT / "logs"


@dataclass(frozen=True)
class Settings:
    """Centraliza os diretórios de dados e logs de cada execução."""

    project_root: Path = PROJECT_ROOT

    def __post_init__(self) -> None:
        object.__setattr__(self, "project_root", Path(self.project_root).expanduser().resolve())

    @property
    def data_dir(self) -> Path:
        return self.project_root / "data"

    @property
    def raw_data_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def fastf1_cache_dir(self) -> Path:
        return self.data_dir / "cache" / "fastf1"

    @property
    def log_dir(self) -> Path:
        return self.project_root / "logs"

    def ensure_directories(self) -> None:
        """Crie a estrutura de dados e logs de forma idempotente."""
        directories = [self.fastf1_cache_dir, self.log_dir]
        directories += [
            self.raw_data_dir / kind for kind in ("sessions", "laps", "telemetry", "circuits")
        ]
        directories += [self.data_dir / kind for kind in ("processed", "features")]
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
