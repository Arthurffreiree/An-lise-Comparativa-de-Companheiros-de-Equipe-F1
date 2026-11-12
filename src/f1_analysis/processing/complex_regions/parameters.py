"""Parâmetros próprios da 5.3B; limiares de pleno e gap são herdados do recibo da 5.3A."""

import math
from dataclasses import dataclass

ALGORITHM_VERSION = "1"
SCHEMA_VERSION = "1"


@dataclass(frozen=True)
class RegionParameters:
    # Meia largura da janela local ao redor do primeiro e do último anchor do registro.
    anchor_context_seconds: float = 1.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.anchor_context_seconds) or self.anchor_context_seconds <= 0:
            raise ValueError("anchor-context-seconds deve ser finito e positivo")
