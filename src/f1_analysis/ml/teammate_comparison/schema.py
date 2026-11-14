"""Schemas explícitos dos sete produtos da Etapa 7B."""

import pyarrow as pa

from .parameters import FEATURES, MODEL_FEATURES, SCHEMA_VERSION

OBSERVATIONS = "teammate_observations.parquet"
DIFFERENCES = "teammate_differences.parquet"
CLASSIFIER = "teammate_classifier.parquet"
BRAKE_LIFT = "brake_lift_rates.parquet"
HETEROGENEITY = "category_heterogeneity.parquet"
TRANSFER = "category_transfer.parquet"
ROBUSTNESS = "bracket_robustness.parquet"
OUTPUTS = (
    OBSERVATIONS,
    DIFFERENCES,
    CLASSIFIER,
    BRAKE_LIFT,
    HETEROGENEITY,
    TRANSFER,
    ROBUSTNESS,
)

_METADATA = {b"f1_analysis.teammate_comparison_schema_version": SCHEMA_VERSION.encode("ascii")}
_PAIR = [
    pa.field("Scope", pa.string()),
    pa.field("PairId", pa.string()),
    pa.field("Team", pa.string()),
    pa.field("DriverA", pa.string()),
    pa.field("DriverB", pa.string()),
]

# Uma linha por escopo × par × registro × piloto: mediana, referência sem o par e relativo.
OBSERVATION_SCHEMA = pa.schema(
    [
        *_PAIR,
        pa.field("Driver", pa.string()),
        pa.field("Role", pa.string()),
        pa.field("Season", pa.int64()),
        pa.field("Round", pa.int64()),
        pa.field("Session", pa.string()),
        pa.field("ComplexId", pa.string()),
        pa.field("SpeedCategory", pa.string()),
        pa.field("Passages", pa.int64()),
        pa.field("ReferenceDrivers", pa.int64()),
        *[
            pa.field(f"{feature}{suffix}", pa.float64())
            for feature in FEATURES
            for suffix in ("", "Reference", "Relative")
        ],
    ],
    metadata=_METADATA,
)

# Uma linha por escopo × par × categoria (ou all) × feature.
DIFFERENCE_SCHEMA = pa.schema(
    [
        *_PAIR,
        pa.field("Category", pa.string()),
        pa.field("Feature", pa.string()),
        pa.field("FeatureRole", pa.string()),
        pa.field("Records", pa.int64()),
        pa.field("Rounds", pa.int64()),
        pa.field("MedianDifference", pa.float64()),
        pa.field("CiLow", pa.float64()),
        pa.field("CiHigh", pa.float64()),
        pa.field("ShareAGreater", pa.float64()),
        pa.field("ShareBGreater", pa.float64()),
        pa.field("Status", pa.string()),
    ],
    metadata=_METADATA,
)

# Uma linha por escopo × par: AUC fora da amostra, nulo por permutação em blocos e coeficientes.
CLASSIFIER_SCHEMA = pa.schema(
    [
        *_PAIR,
        pa.field("Records", pa.int64()),
        pa.field("Rounds", pa.int64()),
        pa.field("Observations", pa.int64()),
        pa.field("Auc", pa.float64()),
        pa.field("NullAucMedian", pa.float64()),
        pa.field("NullAucP95", pa.float64()),
        pa.field("PValue", pa.float64()),
        pa.field("PValueHolm", pa.float64()),
        *[pa.field(f"Coef{feature}", pa.float64()) for feature in MODEL_FEATURES],
        *[pa.field(f"SignStability{feature}", pa.float64()) for feature in MODEL_FEATURES],
        pa.field("Status", pa.string()),
    ],
    metadata=_METADATA,
)

# Uma linha por par × registro em que os dois têm passagens com intervenção suficientes.
BRAKE_LIFT_SCHEMA = pa.schema(
    [
        pa.field("PairId", pa.string()),
        pa.field("Team", pa.string()),
        pa.field("DriverA", pa.string()),
        pa.field("DriverB", pa.string()),
        pa.field("Season", pa.int64()),
        pa.field("Round", pa.int64()),
        pa.field("Session", pa.string()),
        pa.field("ComplexId", pa.string()),
        pa.field("SpeedCategory", pa.string()),
        pa.field("InterventionPassagesA", pa.int64()),
        pa.field("InterventionPassagesB", pa.int64()),
        pa.field("BrakePassagesA", pa.int64()),
        pa.field("BrakePassagesB", pa.int64()),
        pa.field("BrakeRateA", pa.float64()),
        pa.field("BrakeRateB", pa.float64()),
        pa.field("BrakeRateDifference", pa.float64()),
        pa.field("Highlight", pa.bool_()),
    ],
    metadata=_METADATA,
)

# F1: uma linha por par × feature; as medianas por categoria estão em teammate_differences.
HETEROGENEITY_SCHEMA = pa.schema(
    [
        *_PAIR,
        pa.field("Feature", pa.string()),
        pa.field("Categories", pa.list_(pa.field("element", pa.string()))),
        pa.field("Records", pa.int64()),
        pa.field("Rounds", pa.int64()),
        pa.field("Range", pa.float64()),
        pa.field("NullRangeMedian", pa.float64()),
        pa.field("NullRangeP95", pa.float64()),
        pa.field("PValue", pa.float64()),
        pa.field("PValueHolm", pa.float64()),
        pa.field("Status", pa.string()),
    ],
    metadata=_METADATA,
)

# F2: uma linha por par × categoria alvo, com e sem a categoria no treino.
TRANSFER_SCHEMA = pa.schema(
    [
        *_PAIR,
        pa.field("Category", pa.string()),
        pa.field("Records", pa.int64()),
        pa.field("Rounds", pa.int64()),
        pa.field("AucAllCategories", pa.float64()),
        pa.field("NullAllP95", pa.float64()),
        pa.field("PValueAll", pa.float64()),
        pa.field("PValueAllHolm", pa.float64()),
        pa.field("AucWithoutCategory", pa.float64()),
        pa.field("NullWithoutP95", pa.float64()),
        pa.field("PValueWithout", pa.float64()),
        pa.field("PValueWithoutHolm", pa.float64()),
        pa.field("AucDrop", pa.float64()),
        pa.field("Status", pa.string()),
    ],
    metadata=_METADATA,
)

# G: uma linha por par × cenário × alvo (feature da diferença pareada ou classifier).
ROBUSTNESS_SCHEMA = pa.schema(
    [
        *_PAIR,
        pa.field("Scenario", pa.string()),
        pa.field("Target", pa.string()),
        pa.field("Records", pa.int64()),
        pa.field("Rounds", pa.int64()),
        # Mediana de A − B ou AUC; no cenário uniform, mediana entre os sorteios.
        pa.field("Estimate", pa.float64()),
        # Cenários determinísticos: IC 95% por bootstrap de rounds (diferenças).
        pa.field("CiLow", pa.float64()),
        pa.field("CiHigh", pa.float64()),
        # Cenário uniform: percentis 2,5 e 97,5 entre os sorteios.
        pa.field("DrawLow", pa.float64()),
        pa.field("DrawHigh", pa.float64()),
        # Fração dos sorteios (uniform) ou 0/1 (determinísticos) com o mesmo sinal do ponto
        # médio.
        pa.field("SameSignShare", pa.float64()),
        pa.field("NullAucP95", pa.float64()),
        # Cenário uniform: fração dos sorteios com AUC acima do p95 nulo da análise B.
        pa.field("AboveNullShare", pa.float64()),
        pa.field("Status", pa.string()),
    ],
    metadata=_METADATA,
)

SCHEMAS = {
    OBSERVATIONS: OBSERVATION_SCHEMA,
    DIFFERENCES: DIFFERENCE_SCHEMA,
    CLASSIFIER: CLASSIFIER_SCHEMA,
    BRAKE_LIFT: BRAKE_LIFT_SCHEMA,
    HETEROGENEITY: HETEROGENEITY_SCHEMA,
    TRANSFER: TRANSFER_SCHEMA,
    ROBUSTNESS: ROBUSTNESS_SCHEMA,
}
