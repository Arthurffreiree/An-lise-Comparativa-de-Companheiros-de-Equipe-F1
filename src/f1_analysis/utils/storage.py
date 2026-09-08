"""JSON auditável e Parquet com substituição atômica de cada arquivo."""

import json
import logging
import math
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


def json_value(value: Any) -> Any:
    """Converta escalares pandas/numpy e tempos sem produzir NaN em JSON."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()
    if isinstance(value, (timedelta, pd.Timedelta)):
        return pd.Timedelta(value).isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "item"):
        return json_value(value.item())
    if isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Tipo não serializável em JSON: {type(value).__name__}")


def should_skip(path: Path, force: bool) -> bool:
    if path.is_file() and not force:
        logger.info("%s already collected. Skipping.", path)
        return True
    return False


@contextmanager
def atomic_target(path: Path) -> Iterator[Path]:
    """Preserve a versão anterior se a escrita falhar antes da substituição."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False
    ) as handle:
        temporary = Path(handle.name)
    try:
        yield temporary
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(data: dict, path: Path, *, force: bool = False) -> bool:
    """Retorne True quando gravado e False quando já existe."""
    if should_skip(path, force):
        return False
    content = json.dumps(json_value(data), ensure_ascii=False, indent=2, allow_nan=False)
    with atomic_target(path) as temporary:
        temporary.write_text(content + "\n", encoding="utf-8")
    return True


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_parquet(data: pd.DataFrame, path: Path, *, force: bool = False) -> bool:
    """Preserve todas as colunas e tipos; falhe explicitamente se incompatíveis."""
    if should_skip(path, force):
        return False
    with atomic_target(path) as temporary:
        pd.DataFrame(data).to_parquet(temporary, engine="pyarrow", index=False)
    return True
