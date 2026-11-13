"""Versões e o único parâmetro próprio da Etapa 6."""

import math
from dataclasses import dataclass

ALGORITHM_VERSION = "1"
SCHEMA_VERSION = "1"


@dataclass(frozen=True)
class FeatureParameters:
    # Distância temporal máxima entre o anchor (5.1) e a amostra car válida cuja Speed é usada.
    # Auditoria de 2026-11-12 nos 5.948 anchors utilizáveis: mediana 0,066 s, p99 0,227 s;
    # 0,25 s equivale a cerca de um intervalo de amostragem do canal car.
    max_anchor_speed_delta_seconds: float = 0.25

    def __post_init__(self) -> None:
        value = self.max_anchor_speed_delta_seconds
        if not math.isfinite(value) or not 0 < value <= 1.0:
            raise ValueError("max-anchor-speed-delta-seconds deve estar em (0, 1]")
