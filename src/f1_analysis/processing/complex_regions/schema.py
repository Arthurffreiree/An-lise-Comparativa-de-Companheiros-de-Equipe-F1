"""Schema explícito de complex_passages.parquet (uma linha por volta e registro 5.3A)."""

import pyarrow as pa

from .parameters import SCHEMA_VERSION


def _list(dtype):
    return pa.list_(pa.field("element", dtype))


STRINGS = _list(pa.string())
INTEGERS = _list(pa.int64())
FLOATS = _list(pa.float64())

PASSAGE_SCHEMA = pa.schema(
    [
        # Identificação: volta e registro estrutural herdado da 5.3A.
        pa.field("Season", pa.int64()),
        pa.field("Round", pa.int64()),
        pa.field("Session", pa.string()),
        pa.field("Driver", pa.string()),
        pa.field("DriverNumber", pa.string()),
        pa.field("LapNumber", pa.int64()),
        pa.field("QualifyingSegment", pa.string()),
        pa.field("RecordOrder", pa.int64()),
        pa.field("ComplexId", pa.string()),
        pa.field("RowType", pa.string()),
        pa.field("IdentificationStatus", pa.string()),
        pa.field("MarkerIndices", INTEGERS),
        pa.field("MarkerLabels", STRINGS),
        pa.field("StructuralLimitations", STRINGS),
        # Referência: anchors 5.1 e janelas de atribuição (não são limites físicos).
        pa.field("LapStartSessionTimeSeconds", pa.float64()),
        pa.field("AnchorSessionTimesSeconds", FLOATS),
        pa.field("AnchorRawRowIndices", INTEGERS),
        pa.field("AnchorMappingStatuses", STRINGS),
        pa.field("AnchorLimitations", STRINGS),
        pa.field("ReferenceStartSessionTimeSeconds", pa.float64()),
        pa.field("ReferenceEndSessionTimeSeconds", pa.float64()),
        pa.field("ReferenceStartMethod", pa.string()),
        pa.field("ReferenceEndMethod", pa.string()),
        pa.field("LocalStartSessionTimeSeconds", pa.float64()),
        pa.field("LocalEndSessionTimeSeconds", pa.float64()),
        # Operacional: episódios 5.3A associados aos marcadores do registro na volta.
        pa.field("InterventionStatus", pa.string()),
        pa.field("NoDetectedIntervention", pa.bool_()),
        pa.field("OperationalEpisodeIds", INTEGERS),
        pa.field("OperationalEventIds", STRINGS),
        pa.field("OperationalStartEarliestSessionTimeSeconds", pa.float64()),
        pa.field("OperationalStartLatestSessionTimeSeconds", pa.float64()),
        pa.field("OperationalStartCarRawRowIndex", pa.int64()),
        pa.field("OperationalStartKind", pa.string()),
        pa.field("FullThrottleReturnEarliestSessionTimeSeconds", pa.float64()),
        pa.field("FullThrottleReturnLatestSessionTimeSeconds", pa.float64()),
        pa.field("FullThrottleReturnCarRawRowIndex", pa.int64()),
        pa.field("PostReturnFullThrottleSeconds", pa.float64()),
        pa.field("SustainedFullThrottleConfirmed", pa.bool_()),
        pa.field("SustainedFullThrottleConfirmedSessionTimeSeconds", pa.float64()),
        pa.field("MaxInternalFullThrottleSeconds", pa.float64()),
        pa.field("LeftCensored", pa.bool_()),
        pa.field("RightCensored", pa.bool_()),
        pa.field("CrossesReferenceStart", pa.bool_()),
        pa.field("CrossesReferenceEnd", pa.bool_()),
        pa.field("SharedEpisodeWith", STRINGS),
        pa.field("CandidateEpisodeIds", INTEGERS),
        pa.field("CandidateMinimumNumbers", INTEGERS),
        # Qualidade da passagem, independente do status estrutural.
        pa.field("ReferenceCoverageStatus", pa.string()),
        pa.field("LocalCoverageStatus", pa.string()),
        pa.field("ReferenceCarSampleCount", pa.int64()),
        pa.field("ReferenceInvalidCarSampleCount", pa.int64()),
        pa.field("ReferenceMaxCarGapSeconds", pa.float64()),
        pa.field("ReferencePosSampleCount", pa.int64()),
        pa.field("PassageQualityStatus", pa.string()),
        pa.field("QualityLimitations", STRINGS),
    ],
    metadata={b"f1_analysis.complex_regions_schema_version": SCHEMA_VERSION.encode("ascii")},
)
