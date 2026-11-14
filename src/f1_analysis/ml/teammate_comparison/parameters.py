"""Versões, features, escopos e parâmetros da Etapa 7B."""

from dataclasses import dataclass

ALGORITHM_VERSION = "1"
SCHEMA_VERSION = "1"
# Features do classificador e da comparação pareada (Etapa 6, só passagens com freio).
MODEL_FEATURES = (
    "InterventionStartOffsetSeconds",
    "BrakeDurationSeconds",
    "RecoveryTimeSeconds",
)
# Só descritiva: comparada aos pares, fora do classificador.
DESCRIPTIVE_FEATURES = ("AssociatedMinSpeedKmh",)
FEATURES = MODEL_FEATURES + DESCRIPTIVE_FEATURES
# all = análise principal; os outros dois são sensibilidades.
SCOPES = ("all", "without_complementary", "q1_only")
# Orientação A − B dos pares prioritários; os demais pares seguem a ordem alfabética.
PRIORITY_PAIRS = (("NOR", "PIA"), ("RUS", "ANT"), ("HAM", "LEC"))


@dataclass(frozen=True)
class ComparisonParameters:
    # Categorias da 7A usadas em A e B; a alta (pé embaixo) fica fora.
    categories: tuple[str, ...] = ("low", "medium_low", "medium", "medium_high")
    # Observação piloto × registro: mediana de pelo menos min_passages passagens válidas.
    min_passages: int = 2
    # Referência do registro: mediana de outros pilotos, sem os dois companheiros.
    min_reference_drivers: int = 5
    # Par analisado só com registros e rounds suficientes em comum.
    min_common_records: int = 20
    min_common_rounds: int = 5
    # Diferença pareada por categoria só com registros suficientes.
    min_category_records: int = 10
    bootstrap_samples: int = 2000
    permutations: int = 1000
    random_state: int = 42
    logistic_c: float = 1.0
    # Sensibilidades: circuitos complementares (Xangai e Suzuka em 2026) e só o Q1.
    complementary_rounds: tuple[int, ...] = (2, 3)
    sensitivity_segment: str = "Q1"
    # Freio × alívio: passagens mínimas por piloto e diferença de taxa destacada.
    brake_rate_min_passages: int = 3
    brake_rate_highlight: float = 0.5
    # G: sorteios uniformes dentro dos intervalos de amostragem das features.
    uncertainty_draws: int = 200

    def __post_init__(self) -> None:
        if not self.categories:
            raise ValueError("categories não pode ser vazio")
        positive = (
            self.min_passages,
            self.min_reference_drivers,
            self.min_common_records,
            self.min_common_rounds,
            self.min_category_records,
            self.bootstrap_samples,
            self.permutations,
            self.brake_rate_min_passages,
            self.uncertainty_draws,
        )
        if min(positive) < 1:
            raise ValueError("mínimos, reamostragens e permutações devem ser positivos")
        if self.min_common_rounds < 2:
            raise ValueError("min_common_rounds deve ser pelo menos 2 (validação por round)")
        if self.logistic_c <= 0:
            raise ValueError("logistic_c deve ser positivo")
        if not 0 < self.brake_rate_highlight <= 1:
            raise ValueError("brake_rate_highlight deve estar em (0, 1]")
