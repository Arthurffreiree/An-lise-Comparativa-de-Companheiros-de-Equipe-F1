"""Parâmetros operacionais da identificação por consenso (Etapa 5.3A)."""

import math
from dataclasses import asdict, dataclass

from f1_analysis.processing.telemetry.throttle_events import ThrottleParameters

ALGORITHM_VERSION = "1"
SCHEMA_VERSION = "1"


@dataclass(frozen=True)
class ComplexParameters:
    full_throttle_threshold: float = ThrottleParameters().full_throttle
    min_full_throttle_duration_seconds: float = 0.75
    min_full_throttle_samples: int = 3
    max_gap_seconds: float = 1.0
    association_margin_seconds: float = 0.5
    min_eligible_drivers: int = 3
    separate_rate: float = 2 / 3
    join_rate: float = 1 / 3

    def __post_init__(self) -> None:
        if any(not math.isfinite(value) for value in asdict(self).values()):
            raise ValueError("Todos os parâmetros devem ser finitos")
        if not 0 < self.full_throttle_threshold <= 100:
            raise ValueError("full-throttle-threshold deve estar em (0, 100]")
        if self.min_full_throttle_duration_seconds <= 0:
            raise ValueError("min-full-throttle-duration-seconds deve ser positivo")
        if self.max_gap_seconds <= 0 or self.association_margin_seconds < 0:
            raise ValueError("Gap deve ser positivo; margem de associação, não negativa")
        for name in ("min_full_throttle_samples", "min_eligible_drivers"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} deve ser inteiro positivo")
        if not 0 <= self.join_rate < self.separate_rate <= 1:
            raise ValueError("Exige 0 <= join-rate < separate-rate <= 1")
