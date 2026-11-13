"""Schemas explícitos dos três produtos da Etapa 5.4."""

import pyarrow as pa

from .parameters import SCHEMA_VERSION


def _list(dtype):
    return pa.list_(pa.field("element", dtype))


STRINGS = _list(pa.string())
INTEGERS = _list(pa.int64())
METADATA = {b"f1_analysis.complex_associations_schema_version": SCHEMA_VERSION.encode("ascii")}
LAP_FIELDS = [
    pa.field("Season", pa.int64()),
    pa.field("Round", pa.int64()),
    pa.field("Session", pa.string()),
    pa.field("Driver", pa.string()),
    pa.field("DriverNumber", pa.string()),
    pa.field("LapNumber", pa.int64()),
    pa.field("QualifyingSegment", pa.string()),
]
ASSIGNMENT_FIELDS = [
    pa.field("AssignedComplexId", pa.string()),
    pa.field("CandidateComplexIds", STRINGS),
    pa.field("AssignmentStatus", pa.string()),
    pa.field("AssignmentMethod", pa.string()),
    pa.field("AssignmentReason", pa.string()),
    pa.field("AssignmentLimitations", STRINGS),
]

# Uma linha por evento 4.1/4.2 da push lap; identidade "<EventType>:<EventNumber>" da 5.3A.
EVENT_ASSIGNMENT_SCHEMA = pa.schema(
    LAP_FIELDS
    + [
        pa.field("SourceProduct", pa.string()),
        pa.field("EventType", pa.string()),
        pa.field("EventNumber", pa.int64()),
        pa.field("EventId", pa.string()),
        pa.field("EventStatus", pa.string()),
        pa.field("EventLimitations", STRINGS),
        pa.field("EventExcluded", pa.bool_()),
        pa.field("EventEligible", pa.bool_()),
        pa.field("StartEarliestSessionTimeSeconds", pa.float64()),
        pa.field("StartLatestSessionTimeSeconds", pa.float64()),
        pa.field("EndEarliestSessionTimeSeconds", pa.float64()),
        pa.field("EndLatestSessionTimeSeconds", pa.float64()),
        pa.field("RelatedBrakeEventId", pa.string()),
        pa.field("OverlapOperationalSampleCount", pa.int64()),
        pa.field("EpisodeIds", INTEGERS),
    ]
    + ASSIGNMENT_FIELDS,
    metadata=METADATA,
)

# Uma linha por mínimo 5.2 da push lap; valores originais preservados.
MINIMUM_ASSIGNMENT_SCHEMA = pa.schema(
    LAP_FIELDS
    + [
        pa.field("MinimumNumber", pa.int64()),
        pa.field("MinSpeedKmh", pa.float64()),
        pa.field("ProminenceKmh", pa.float64()),
        pa.field("ProminenceClass", pa.string()),
        pa.field("MinimumStatus", pa.string()),
        pa.field("PlateauStartSessionTimeSeconds", pa.float64()),
        pa.field("PlateauEndSessionTimeSeconds", pa.float64()),
        pa.field("MinimumLimitations", STRINGS),
        pa.field("MinimumEligible", pa.bool_()),
    ]
    + ASSIGNMENT_FIELDS,
    metadata=METADATA,
)

# Uma linha por passagem da 5.3B, com listas de identificadores atribuídos e ambíguos.
PASSAGE_ASSOCIATION_SCHEMA = pa.schema(
    LAP_FIELDS
    + [
        pa.field("RecordOrder", pa.int64()),
        pa.field("ComplexId", pa.string()),
        pa.field("RowType", pa.string()),
        pa.field("IdentificationStatus", pa.string()),
        pa.field("PassageQualityStatus", pa.string()),
        pa.field("InterventionStatus", pa.string()),
        pa.field("BrakingEventIds", STRINGS),
        pa.field("ThrottleReductionEventIds", STRINGS),
        pa.field("ThrottleRecoveryEventIds", STRINGS),
        pa.field("CoastingEventIds", STRINGS),
        pa.field("BrakeThrottleOverlapEventIds", STRINGS),
        pa.field("MinimumNumbers", INTEGERS),
        pa.field("AmbiguousEventIds", STRINGS),
        pa.field("AmbiguousMinimumNumbers", INTEGERS),
        pa.field("AssignedEventCount", pa.int64()),
        pa.field("EligibleAssignedEventCount", pa.int64()),
        pa.field("AmbiguousEventCount", pa.int64()),
        pa.field("AssignedMinimumCount", pa.int64()),
        pa.field("EligibleAssignedMinimumCount", pa.int64()),
        pa.field("AmbiguousMinimumCount", pa.int64()),
        pa.field("AssociationLimitations", STRINGS),
    ],
    metadata=METADATA,
)

SCHEMAS = {
    "event_assignments.parquet": EVENT_ASSIGNMENT_SCHEMA,
    "minimum_assignments.parquet": MINIMUM_ASSIGNMENT_SCHEMA,
    "passage_associations.parquet": PASSAGE_ASSOCIATION_SCHEMA,
}
