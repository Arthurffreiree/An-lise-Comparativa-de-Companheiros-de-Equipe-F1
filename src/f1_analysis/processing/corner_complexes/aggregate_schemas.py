"""Schemas explícitos dos quatro produtos agregados da Etapa 5.3A."""

import pyarrow as pa

from .parameters import SCHEMA_VERSION


def _list(dtype):
    return pa.list_(pa.field("element", dtype))


SESSION_FIELDS = [
    pa.field("Season", pa.int64()),
    pa.field("Round", pa.int64()),
    pa.field("Session", pa.string()),
]
STRINGS = _list(pa.string())
INTEGERS = _list(pa.int64())
REASON_COUNTS = _list(pa.struct([("Reason", pa.string()), ("Count", pa.int64())]))
BOUNDARY_FIELDS = [
    pa.field("BoundaryId", pa.string()),
    pa.field("BoundaryType", pa.string()),
    pa.field("LeftMarkerIndex", pa.int64()),
    pa.field("RightMarkerIndex", pa.int64()),
    pa.field("LeftMarkerLabel", pa.string()),
    pa.field("RightMarkerLabel", pa.string()),
    pa.field("SkippedMarkerIndices", INTEGERS),
    pa.field("ProvisionalSkippedMarkerIndices", INTEGERS),
    pa.field("IsStructuralBoundary", pa.bool_()),
    pa.field("EvaluationStatus", pa.string()),
    pa.field("DefinitionLimitations", STRINGS),
]
MARKER_DRIVER_VOTE = pa.struct(
    [
        ("Driver", pa.string()),
        ("DriverNumber", pa.string()),
        ("TotalLaps", pa.int64()),
        ("EligibleLaps", pa.int64()),
        ("InterventionLaps", pa.int64()),
        ("NoInterventionLaps", pa.int64()),
        ("InterventionRate", pa.float64()),
        ("DriverVote", pa.string()),
        ("LapNumbers", INTEGERS),
        ("Limitations", STRINGS),
    ]
)
MARKER_OBSERVATION = pa.struct(
    [
        ("Driver", pa.string()),
        ("DriverNumber", pa.string()),
        ("LapNumber", pa.int64()),
        ("QualifyingSegment", pa.string()),
        ("AssociationStatus", pa.string()),
        ("AssociationMethod", pa.string()),
        ("EpisodeId", pa.int64()),
        ("EpisodeOffsetSeconds", pa.float64()),
        ("PreviousEpisodeId", pa.int64()),
        ("PreviousEpisodeGapSeconds", pa.float64()),
        ("PreviousEpisodeEligible", pa.bool_()),
        ("NextEpisodeId", pa.int64()),
        ("NextEpisodeGapSeconds", pa.float64()),
        ("NextEpisodeEligible", pa.bool_()),
        ("HasBraking", pa.bool_()),
        ("HasThrottleReduction", pa.bool_()),
        ("EventIds", STRINGS),
        ("MinimumNumbers", INTEGERS),
        ("Limitations", STRINGS),
    ]
)


def _schema(fields):
    return pa.schema(
        SESSION_FIELDS + fields,
        metadata={b"f1_analysis.corner_complexes_schema_version": SCHEMA_VERSION.encode("ascii")},
    )


MARKER_STATES_SCHEMA = _schema(
    [
        pa.field("MarkerIndex", pa.int64()),
        pa.field("MarkerNumber", pa.int64()),
        pa.field("MarkerLetter", pa.string()),
        pa.field("MarkerLabel", pa.string()),
        pa.field("MarkerState", pa.string()),
    ]
    + [
        pa.field(name, pa.int64())
        for name in (
            "TotalLaps",
            "EligibleLaps",
            "InterventionLaps",
            "BrakingLaps",
            "ThrottleReductionLaps",
            "BothInterventionsLaps",
            "NoInterventionLaps",
            "AmbiguousLaps",
            "InsufficientDataLaps",
            "TotalDrivers",
            "EligibleDrivers",
            "InterveningDrivers",
            "NonInterveningDrivers",
        )
    ]
    + [
        pa.field("InterventionRate", pa.float64()),
        pa.field("DriverVotes", _list(MARKER_DRIVER_VOTE)),
        pa.field("Observations", _list(MARKER_OBSERVATION)),
        pa.field("AbstentionReasons", REASON_COUNTS),
        pa.field("Limitations", STRINGS),
    ]
)

DRIVER_BOUNDARY_VOTES_SCHEMA = _schema(
    BOUNDARY_FIELDS
    + [
        pa.field("Driver", pa.string()),
        pa.field("DriverNumber", pa.string()),
        pa.field("DriverVote", pa.string()),
        pa.field("TotalLaps", pa.int64()),
        pa.field("EligibleLaps", pa.int64()),
        pa.field("AbstainedLaps", pa.int64()),
        pa.field("LapNumbers", INTEGERS),
        pa.field("LapDecisions", STRINGS),
        pa.field("FullThrottleDurationsSeconds", _list(pa.float64())),
        pa.field("EligibleDurationsSeconds", _list(pa.float64())),
    ]
    + [
        pa.field(name, pa.float64())
        for name in (
            "MedianFullThrottleDurationSeconds",
            "MedianEligibleDurationSeconds",
            "MinEligibleDurationSeconds",
            "MaxEligibleDurationSeconds",
            "Q25EligibleDurationSeconds",
            "Q75EligibleDurationSeconds",
        )
    ]
    + [pa.field("AbstentionReasons", REASON_COUNTS), pa.field("Limitations", STRINGS)]
)

BOUNDARY_CONSENSUS_SCHEMA = _schema(
    BOUNDARY_FIELDS
    + [pa.field("BoundaryStatus", pa.string())]
    + [
        pa.field(name, pa.int64())
        for name in (
            "TotalDrivers",
            "EligibleDrivers",
            "JoinDrivers",
            "SeparateDrivers",
            "AbstainedDrivers",
            "TotalLaps",
            "EligibleLaps",
            "AbstainedLaps",
        )
    ]
    + [
        pa.field("SeparationRate", pa.float64()),
        pa.field("MedianDriverFullThrottleDurationSeconds", pa.float64()),
        pa.field("MedianDriverEligibleDurationSeconds", pa.float64()),
        pa.field("AbstentionReasons", REASON_COUNTS),
        pa.field("Limitations", STRINGS),
    ]
)

CORNER_COMPLEXES_SCHEMA = _schema(
    [
        pa.field("ComplexId", pa.string()),
        pa.field("RowType", pa.string()),
        pa.field("IdentificationStatus", pa.string()),
        pa.field("MarkerIndices", INTEGERS),
        pa.field("MarkerLabels", STRINGS),
        pa.field("FirstMarkerIndex", pa.int64()),
        pa.field("LastMarkerIndex", pa.int64()),
        pa.field("MarkerCount", pa.int64()),
        pa.field("InternalBoundaryIds", STRINGS),
        pa.field("PreviousBoundaryId", pa.string()),
        pa.field("NextBoundaryId", pa.string()),
        pa.field("PreviousBoundaryStatus", pa.string()),
        pa.field("NextBoundaryStatus", pa.string()),
        pa.field("PreviousComplexId", pa.string()),
        pa.field("NextComplexId", pa.string()),
        pa.field("NeighborPassageIndices", INTEGERS),
        pa.field("Limitations", STRINGS),
    ]
)
