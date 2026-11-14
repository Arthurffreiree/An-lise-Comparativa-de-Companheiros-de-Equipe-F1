"""Versões, parâmetros e nomes das categorias da Etapa 7A."""

from dataclasses import dataclass

# Versão 2: rounds sem contribuição comprovada não bloqueiam o treino; k=5 por padrão.
ALGORITHM_VERSION = "2"
SCHEMA_VERSION = "1"
# Nomes atribuídos depois do treinamento, na ordem crescente dos centroides.
CATEGORY_NAMES = {
    2: ("low", "high"),
    3: ("low", "medium", "high"),
    4: ("low", "medium_low", "medium_high", "high"),
    5: ("low", "medium_low", "medium", "medium_high", "high"),
}


@dataclass(frozen=True)
class CategoryParameters:
    # k=5 escolhido com os 17 circuitos de 2026 (notebooks/step_7a_k5_vs_k3.ipynb).
    n_clusters: int = 5
    random_state: int = 42
    n_init: int = 20
    # Valores de k comparados no recibo; a escolha é n_clusters, decidida com interpretação.
    evaluated_k: tuple[int, ...] = (2, 3, 4, 5)
    # Cobertura do registro: passagens e pilotos válidos; mediana por piloto exige 2 passagens.
    min_valid_passages: int = 10
    min_valid_drivers: int = 5
    min_driver_passages: int = 2

    def __post_init__(self) -> None:
        if self.n_clusters not in CATEGORY_NAMES or self.n_clusters not in self.evaluated_k:
            raise ValueError(f"n-clusters deve estar em {sorted(CATEGORY_NAMES)} e ser avaliado")
        if any(k not in CATEGORY_NAMES for k in self.evaluated_k):
            raise ValueError("evaluated_k só aceita k com nomes de categoria definidos")
        if min(self.n_init, self.min_valid_passages, self.min_valid_drivers) < 1:
            raise ValueError("n-init e critérios de cobertura devem ser positivos")
        if self.min_driver_passages < 1:
            raise ValueError("min_driver_passages deve ser positivo")
