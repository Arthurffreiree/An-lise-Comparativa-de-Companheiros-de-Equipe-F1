"""Evidências por volta, com observações originais preservadas para sensibilidade."""

import pyarrow as pa

from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS


def sequence(dtype):
    return pa.list_(pa.field("element", dtype))


RUN_TYPE = pa.struct(
    [
        pa.field(name, pa.float64())
        for name in (
            "StartSessionTimeSeconds",
            "EndSessionTimeSeconds",
            "DurationSeconds",
            "MaxGapSeconds",
        )
    ]
    + [pa.field(name, pa.int64()) for name in ("SampleCount", "BrakeSamples")]
    + [pa.field("RawRowIndices", sequence(pa.int64()))]
)
ASSOCIATION_TYPE = pa.struct(
    [
        pa.field(name, pa.string())
        for name in ("MarkerLabel", "AssociationStatus", "AssociationMethod", "MappingStatus")
    ]
    + [
        pa.field(name, pa.int64())
        for name in ("MarkerIndex", "EpisodeId", "PreviousEpisodeId", "NextEpisodeId")
    ]
    + [
        pa.field(name, pa.bool_())
        for name in (
            "HasBraking",
            "HasThrottleReduction",
            "PreviousEpisodeEligible",
            "NextEpisodeEligible",
        )
    ]
    + [
        pa.field(name, pa.float64())
        for name in (
            "AnchorSessionTimeSeconds",
            "AnchorLapTimeSeconds",
            "MarkerDistanceMeters",
            "EpisodeOffsetSeconds",
            "PreviousEpisodeGapSeconds",
            "NextEpisodeGapSeconds",
        )
    ]
    + [pa.field(name, sequence(pa.string())) for name in ("EventIds", "Limitations")]
    + [pa.field(name, sequence(pa.int64())) for name in ("MinimumNumbers", "CandidateEpisodeIds")]
    + [pa.field("CandidateSessionTimeSeconds", sequence(pa.float64()))]
)
OBSERVATION_SCHEMA = pa.schema(
    [
        pa.field(name, pa.int64() if name in ("Season", "Round", "LapNumber") else pa.string())
        for name in IDENTITY_FIELDS
    ]
    + [
        pa.field(name, pa.string())
        for name in (
            "BoundaryId",
            "BoundaryType",
            "LeftMarkerLabel",
            "RightMarkerLabel",
            "EvidenceStatus",
            "LapDecision",
            "CoverageStatus",
        )
    ]
    + [
        pa.field(name, pa.int64())
        for name in (
            "LeftMarkerIndex",
            "RightMarkerIndex",
            "LeftEpisodeId",
            "RightEpisodeId",
            "FullThrottleSampleCount",
            "BrakeSamplesDuringFullThrottle",
            "InvalidSampleCount",
            "ShallowDipCount",
            "ShallowDipSampleCount",
        )
    ]
    + [
        pa.field(name, pa.float64())
        for name in (
            "IntervalStartSessionTimeSeconds",
            "IntervalEndSessionTimeSeconds",
            "FullThrottleDurationSeconds",
            "EligibleFullThrottleDurationSeconds",
            "MaxGapSeconds",
            "ShallowDipIgnoredDurationSeconds",
        )
    ]
    + [pa.field(name, pa.bool_()) for name in ("SameEpisode", "IsStructuralBoundary")]
    + [
        pa.field(name, sequence(pa.int64()))
        for name in (
            "SkippedMarkerIndices",
            "IntermediateEpisodeIds",
            "UnassignedIntermediateEpisodeIds",
            "IneligibleIntermediateEpisodeIds",
            "ProvisionalSkippedMarkerIndices",
        )
    ]
    + [
        pa.field(name, sequence(pa.string()))
        for name in ("LeftEventIds", "RightEventIds", "Limitations", "FullThrottleBrakeEventIds")
    ]
    + [pa.field(name, ASSOCIATION_TYPE) for name in ("LeftAssociation", "RightAssociation")]
    + [
        pa.field(name, sequence(RUN_TYPE)) for name in ("FullThrottleRuns", "ShallowDipIgnoredRuns")
    ],
    metadata={b"f1_analysis.corner_complexes_schema_version": b"1"},
)
