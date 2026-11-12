"""Orquestração em memória da 5.3A; não lê nem grava artefatos."""

from collections import Counter, defaultdict

import pandas as pd

from f1_analysis.processing.corner_complexes.aggregate_schemas import (
    BOUNDARY_CONSENSUS_SCHEMA,
    CORNER_COMPLEXES_SCHEMA,
    DRIVER_BOUNDARY_VOTES_SCHEMA,
    MARKER_STATES_SCHEMA,
)
from f1_analysis.processing.corner_complexes.consensus import (
    aggregate_votes,
    build_boundaries,
    form_complexes,
    intermittent_bridges,
    lap_vote,
    marker_consensus,
)
from f1_analysis.processing.corner_complexes.episodes import build_episodes
from f1_analysis.processing.corner_complexes.full_throttle import (
    effective_full_throttle_duration,
    measure_full_throttle,
    prepare_car,
)
from f1_analysis.processing.corner_complexes.intervention_matching import associate_markers
from f1_analysis.processing.corner_complexes.observation_schema import OBSERVATION_SCHEMA
from f1_analysis.processing.corner_mapping.marker_matching import prepare_markers
from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.temporal_validation import Parameters, validate_streams

ALGORITHM_VERSION = "1"
SCHEMA_VERSION = "1"
SCHEMAS = {
    "marker_states.parquet": MARKER_STATES_SCHEMA,
    "boundary_observations.parquet": OBSERVATION_SCHEMA,
    "driver_boundary_votes.parquet": DRIVER_BOUNDARY_VOTES_SCHEMA,
    "boundary_consensus.parquet": BOUNDARY_CONSENSUS_SCHEMA,
    "corner_complexes.parquet": CORNER_COMPLEXES_SCHEMA,
}


def _boundary_observation(boundary, lap, parameters):
    left = lap["associations"][boundary["LeftMarkerIndex"]]
    right = lap["associations"][boundary["RightMarkerIndex"]]
    row = {
        **lap["identity"],
        **boundary,
        "LeftAssociation": left,
        "RightAssociation": right,
        "LeftEpisodeId": left["EpisodeId"],
        "RightEpisodeId": right["EpisodeId"],
        "LeftEventIds": left["EventIds"],
        "RightEventIds": right["EventIds"],
        "SameEpisode": False,
        "FullThrottleRuns": [],
        "ShallowDipIgnoredRuns": [],
        "FullThrottleDurationSeconds": None,
        "EligibleFullThrottleDurationSeconds": None,
        "FullThrottleSampleCount": 0,
        "BrakeSamplesDuringFullThrottle": 0,
        "InvalidSampleCount": 0,
        "ShallowDipCount": 0,
        "ShallowDipSampleCount": 0,
        "IntermediateEpisodeIds": [],
        "UnassignedIntermediateEpisodeIds": [],
        "IneligibleIntermediateEpisodeIds": [],
        "FullThrottleBrakeEventIds": [],
        "CoverageStatus": "insufficient_data",
        "EvidenceStatus": "insufficient_data",
        "Limitations": sorted(
            set(boundary.get("Limitations", []) + left["Limitations"] + right["Limitations"])
        ),
    }
    statuses = {left["AssociationStatus"], right["AssociationStatus"]}
    if "insufficient_data" in statuses:
        pass
    elif "ambiguous" in statuses:
        row["EvidenceStatus"] = "inconclusive"
    elif "no_detected_intervention" in statuses:
        row["EvidenceStatus"] = "marker_without_intervention"
    else:
        first, second = (lap["episode_by_id"][a["EpisodeId"]] for a in (left, right))
        if first["EpisodeId"] == second["EpisodeId"]:
            row.update(
                SameEpisode=True,
                EvidenceStatus="eligible",
                CoverageStatus="covered",
                FullThrottleDurationSeconds=0.0,
                EligibleFullThrottleDurationSeconds=0.0,
                IntervalStartSessionTimeSeconds=first["StartSessionTimeSeconds"],
                IntervalEndSessionTimeSeconds=first["EndSessionTimeSeconds"],
            )
        elif first["EndSessionTimeSeconds"] > second["StartSessionTimeSeconds"]:
            row["EvidenceStatus"] = "inconclusive"
            row["Limitations"].append("inverted_or_overlapping_episodes")
        else:
            start, end = first["EndSessionTimeSeconds"], second["StartSessionTimeSeconds"]
            measured = measure_full_throttle(
                lap["context"],
                start,
                end,
                parameters,
                reduction_intervals=lap["reduction_intervals"],
            )
            limits = row["Limitations"] + measured["Limitations"]
            row.update(measured)
            row.update(
                IntervalStartSessionTimeSeconds=start,
                IntervalEndSessionTimeSeconds=end,
                Limitations=limits,
            )
            intermediate = [
                e
                for e in lap["episodes"]
                if e["EpisodeId"] not in (first["EpisodeId"], second["EpisodeId"])
                and e["StartSessionTimeSeconds"] < end
                and e["EndSessionTimeSeconds"] > start
            ]
            row["IntermediateEpisodeIds"] = [e["EpisodeId"] for e in intermediate]
            row["UnassignedIntermediateEpisodeIds"] = [
                e["EpisodeId"]
                for e in intermediate
                if e["EpisodeId"] in lap["unassigned_episode_ids"]
            ]
            row["IneligibleIntermediateEpisodeIds"] = [
                e["EpisodeId"] for e in intermediate if not e["Eligible"]
            ]
            # Associações válidas permitem avaliar o intervalo. A decisão fica em
            # lap_vote: separate exige um pleno sustentado válido (defeitos em outro
            # trecho não o apagam); join exige cobertura integral e intermediários válidos.
            row["EvidenceStatus"] = "eligible"
            if row["IneligibleIntermediateEpisodeIds"]:
                row["Limitations"].append("ineligible_intermediate_episode")
            row["FullThrottleBrakeEventIds"] = [
                e["EventId"]
                for e in lap["full_throttle_braking"]
                if e["StartSessionTimeSeconds"] <= end and e["EndSessionTimeSeconds"] >= start
            ]
    row["Limitations"] = sorted(set(row["Limitations"]))
    row["LapDecision"] = lap_vote(row, parameters)
    if row["EvidenceStatus"] == "eligible":
        row["EligibleFullThrottleDurationSeconds"] = effective_full_throttle_duration(
            row, parameters
        )
    return row


def analyze_session(
    *,
    laps,
    circuit,
    telemetry,
    braking,
    throttle,
    anchors,
    minima,
    quality_audits,
    parameters,
    identity,
    source_limitations=(),
    lap_limitations=None,
    anchor_parameters=None,
):
    if not laps:
        return {name: [] for name in SCHEMAS}, {
            "selected_laps": 0,
            "reason": "no_selected_push_laps",
            "laps": [],
        }
    raw_markers, marker_audit = prepare_markers(circuit)
    markers = []
    for index, marker in enumerate(
        sorted(
            raw_markers,
            key=lambda m: (m["CornerOrder"] is None, m["CornerOrder"] or m["MarkerRowIndex"]),
        ),
        1,
    ):
        markers.append(
            {
                **marker,
                "MarkerIndex": index,
                "MarkerNumber": marker["CornerNumber"],
                "MarkerLetter": marker["CornerLetter"],
                "MarkerLabel": f"T{marker['CornerNumber']}{marker['CornerLetter']}",
            }
        )
    sources = []
    for rows in (braking, throttle, anchors, minima):
        grouped = defaultdict(list)
        for row in rows:
            grouped[(row["Driver"], row["LapNumber"])].append(row)
        sources.append(grouped)
    drivers = sorted({(r["Driver"], r["DriverNumber"]) for r in laps})
    drivers = [{"Driver": driver, "DriverNumber": number} for driver, number in drivers]
    records, marker_observations, audits = [], [], []
    for selected in laps:
        key = selected["Driver"], selected["LapNumber"]
        lap_identity = {name: selected[name] for name in IDENTITY_FIELDS}
        issues = list(source_limitations) + (lap_limitations or {}).get(key, [])
        data = telemetry.get(key, pd.DataFrame())
        if data.empty:
            issues.append("missing_telemetry")
        else:
            _, _, temporal = validate_streams(
                data, Parameters(max_gap_seconds=parameters.max_gap_seconds)
            )
            if temporal["position_availability"] != "available":
                issues.append("unverified_anchor_car_clock")
        context = prepare_car(data, quality_audits.get(key, {}), parameters)
        own_braking, own_throttle, own_anchors, own_minima = (source[key] for source in sources)
        episodes, episode_audit = build_episodes(context, own_braking, own_throttle, parameters)
        if episode_audit.get("unusable_event_ids"):
            issues.append("unusable_event_intervals")
        associations = associate_markers(
            markers,
            own_anchors,
            own_minima,
            episodes,
            context,
            parameters,
            ambiguity_delta_meters=(anchor_parameters or {}).get("ambiguity_delta_meters"),
            source_limitations=issues,
        )
        marker_observations.extend({**lap_identity, **association} for association in associations)
        assigned = {a["EpisodeId"] for a in associations if a["AssociationStatus"] == "associated"}
        unassigned = [e["EpisodeId"] for e in episodes if e["EpisodeId"] not in assigned]
        record = {
            "identity": lap_identity,
            "context": context,
            "episodes": episodes,
            "episode_by_id": {e["EpisodeId"]: e for e in episodes},
            "associations": {a["MarkerIndex"]: a for a in associations},
            "unassigned_episode_ids": unassigned,
            "reduction_intervals": episode_audit.get("reduction_intervals", []),
            "full_throttle_braking": episode_audit.get("full_throttle_braking_events", []),
        }
        records.append(record)
        audits.append(
            {
                **lap_identity,
                "episodes": episodes,
                "episode_audit": episode_audit,
                "marker_associations": associations,
                "unassigned_episode_ids": unassigned,
                "limitations": issues,
            }
        )
    states = marker_consensus(marker_observations, markers, drivers, identity, parameters)
    boundaries = build_boundaries(markers, states, identity)
    observations = [
        _boundary_observation(b, lap, parameters)
        for b in boundaries
        if b["BoundaryType"] != "wrap"
        for lap in records
    ]
    votes, consensus = aggregate_votes(observations, boundaries, drivers, identity, parameters)
    additional = intermittent_bridges(markers, states, consensus, identity)
    if additional:
        boundaries.extend(additional)
        observations.extend(
            _boundary_observation(b, lap, parameters) for b in additional for lap in records
        )
        votes, consensus = aggregate_votes(observations, boundaries, drivers, identity, parameters)
    complexes = form_complexes(markers, states, consensus, identity)
    return {
        "marker_states.parquet": states,
        "boundary_observations.parquet": observations,
        "driver_boundary_votes.parquet": votes,
        "boundary_consensus.parquet": consensus,
        "corner_complexes.parquet": complexes,
    }, {
        "selected_laps": len(laps),
        "marker_audit": marker_audit,
        "boundaries": boundaries,
        "laps": audits,
        "association_status_counts": dict(
            Counter(r["AssociationStatus"] for r in marker_observations)
        ),
        "association_method_counts": dict(
            Counter(r["AssociationMethod"] for r in marker_observations)
        ),
        "lap_decision_counts": dict(Counter(r["LapDecision"] for r in observations)),
        "unassigned_episode_count": sum(len(r["unassigned_episode_ids"]) for r in records),
    }
