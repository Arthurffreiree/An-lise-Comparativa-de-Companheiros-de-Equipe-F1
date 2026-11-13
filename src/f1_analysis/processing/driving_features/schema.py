"""Schema explícito de driving_features.parquet (uma linha por passagem da 5.3B)."""

import pyarrow as pa

from .parameters import SCHEMA_VERSION

OUTPUT = "driving_features.parquet"
AVAILABLE = "available"


def _list(dtype):
    return pa.list_(pa.field("element", dtype))


STRINGS = _list(pa.string())
INTEGERS = _list(pa.int64())


def _bracketed(name):
    """Feature temporal: estimativa central (pontos médios), limites e status."""
    return [
        pa.field(f"{name}Seconds", pa.float64()),
        pa.field(f"{name}MinSeconds", pa.float64()),
        pa.field(f"{name}MaxSeconds", pa.float64()),
        pa.field(f"{name}Status", pa.string()),
    ]


FEATURE_SCHEMA = pa.schema(
    [
        # Identidade da passagem e contexto herdado da 5.3B.
        pa.field("Season", pa.int64()),
        pa.field("Round", pa.int64()),
        pa.field("Session", pa.string()),
        pa.field("Driver", pa.string()),
        pa.field("DriverNumber", pa.string()),
        pa.field("LapNumber", pa.int64()),
        pa.field("QualifyingSegment", pa.string()),
        pa.field("Team", pa.string()),
        pa.field("RecordOrder", pa.int64()),
        pa.field("ComplexId", pa.string()),
        pa.field("RowType", pa.string()),
        pa.field("IdentificationStatus", pa.string()),
        pa.field("PassageQualityStatus", pa.string()),
        pa.field("InterventionStatus", pa.string()),
        # 1. Menor mínimo elegível atribuído pela 5.4.
        pa.field("AssociatedMinSpeedKmh", pa.float64()),
        pa.field("AssociatedMinSpeedStatus", pa.string()),
        pa.field("AssociatedMinimumNumber", pa.int64()),
        pa.field("AssociatedMinimumNumbers", INTEGERS),
        # 2. Speed observada perto dos anchors utilizáveis (não é velocidade de apex).
        pa.field("AnchorSpeedKmh", pa.float64()),
        pa.field("AnchorSpeedStatus", pa.string()),
        pa.field("AnchorSpeedMarkerIndex", pa.int64()),
        pa.field("AnchorCount", pa.int64()),
        pa.field("AnchorUsableCount", pa.int64()),
        pa.field("AnchorSpeedMaxDeltaSeconds", pa.float64()),
        # 3. Presença de frenagem: null = Unknown, com motivo no status.
        pa.field("BrakeObserved", pa.bool_()),
        pa.field("BrakeObservedStatus", pa.string()),
        # 4. Soma das frenagens confiáveis atribuídas (brackets da 4.1).
        *_bracketed("BrakeDuration"),
        pa.field("BrakingEventIds", STRINGS),
        pa.field("SuspectBrakingEventIds", STRINGS),
        # 5. Profundidade do alívio, só em passagens sem frenagem (ThrottleMinPercent da 4.2).
        pa.field("LiftMinThrottlePct", pa.float64()),
        pa.field("LiftMinThrottleStatus", pa.string()),
        pa.field("LiftEventIds", STRINGS),
        # 6. Início da janela operacional da 5.3B menos o primeiro anchor do registro.
        *_bracketed("InterventionStartOffset"),
        # 7. TimeToFullThrottle (4.2) da recuperação que encerra a janela operacional.
        *_bracketed("RecoveryTime"),
        pa.field("RecoveryEventId", pa.string()),
        pa.field("RecoveryFullThrottleStatus", pa.string()),
        # 8. Duração da janela operacional da 5.3B; contexto, não feature de estilo.
        *_bracketed("OperationalDuration"),
        pa.field("FeatureLimitations", STRINGS),
    ],
    metadata={b"f1_analysis.driving_features_schema_version": SCHEMA_VERSION.encode("ascii")},
)

# (coluna de valor, coluna de status) de cada feature; null exige status diferente de available.
FEATURES = {
    "AssociatedMinSpeedKmh": "AssociatedMinSpeedStatus",
    "AnchorSpeedKmh": "AnchorSpeedStatus",
    "BrakeDurationSeconds": "BrakeDurationStatus",
    "LiftMinThrottlePct": "LiftMinThrottleStatus",
    "InterventionStartOffsetSeconds": "InterventionStartOffsetStatus",
    "RecoveryTimeSeconds": "RecoveryTimeStatus",
    "OperationalDurationSeconds": "OperationalDurationStatus",
}
