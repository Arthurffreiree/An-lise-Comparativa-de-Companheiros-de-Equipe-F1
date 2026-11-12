"""Votos equilibrados por piloto e grupos operacionais, sem inferência geométrica."""

from collections import Counter
from statistics import median

from .aggregate_schemas import BOUNDARY_FIELDS, MARKER_OBSERVATION
from .full_throttle import effective_full_throttle_duration
from .parameters import ComplexParameters

PARTICIPATING_STATES = {"intervention_observed", "intermittent_intervention"}
ELIGIBLE_MARKER_STATES = {"associated", "no_detected_intervention"}
DECIDED = {"join", "separate"}


def _drivers(drivers):
    normalized = {}
    for driver in drivers:
        item = {"Driver": driver, "DriverNumber": None} if isinstance(driver, str) else driver
        normalized[item["Driver"]] = {
            "Driver": item["Driver"],
            "DriverNumber": item.get("DriverNumber"),
        }
    return [normalized[k] for k in sorted(normalized)]


def _reasons(rows, statuses, eligible):
    counts = Counter()
    for row, status in zip(rows, statuses, strict=True):
        if status not in eligible:
            counts[status] += 1
            counts.update(set(row.get("Limitations") or []))
    return [{"Reason": reason, "Count": count} for reason, count in sorted(counts.items())]


def _combined_reasons(rows):
    counts = Counter()
    for row in rows:
        for item in row["AbstentionReasons"]:
            counts[item["Reason"]] += item["Count"]
    return [{"Reason": reason, "Count": count} for reason, count in sorted(counts.items())]


def _limits(rows):
    return sorted({limitation for row in rows for limitation in row.get("Limitations", [])})


def _quantile(values, q):
    if not values:
        return None
    ordered = sorted(values)
    offset = (len(ordered) - 1) * q
    low = int(offset)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (offset - low)


def consensus_status(positive, eligible, params: ComplexParameters):
    """Consenso com limites estritos; igualdade aos limites continua ambígua."""
    if eligible < params.min_eligible_drivers:
        return "insufficient_support"
    rate = positive / eligible
    if rate > params.separate_rate:
        return "separate"
    if rate < params.join_rate:
        return "join"
    return "ambiguous"


def marker_consensus(marker_observations, markers, drivers, identity, params):
    """Cada piloto intervém se > metade de suas voltas elegíveis têm episódio."""
    drivers = _drivers(drivers)
    result = []
    states = {
        "separate": "intervention_observed",
        "join": "no_detected_intervention",
        "ambiguous": "intermittent_intervention",
        "insufficient_support": "insufficient_evidence",
    }
    for marker in markers:
        rows = sorted(
            (r for r in marker_observations if r["MarkerIndex"] == marker["MarkerIndex"]),
            key=lambda r: (r["Driver"], r["LapNumber"]),
        )
        votes = []
        for driver in drivers:
            laps = [r for r in rows if r["Driver"] == driver["Driver"]]
            eligible = [r for r in laps if r["AssociationStatus"] in ELIGIBLE_MARKER_STATES]
            count = sum(r["AssociationStatus"] == "associated" for r in eligible)
            rate = count / len(eligible) if eligible else None
            vote = "insufficient_data"
            if rate is not None:
                vote = "intervention" if rate > 0.5 else "no_intervention"
            votes.append(
                {
                    **driver,
                    "TotalLaps": len(laps),
                    "EligibleLaps": len(eligible),
                    "InterventionLaps": count,
                    "NoInterventionLaps": len(eligible) - count,
                    "InterventionRate": rate,
                    "DriverVote": vote,
                    "LapNumbers": [r["LapNumber"] for r in eligible],
                    "Limitations": ["single_eligible_lap"] if len(eligible) == 1 else [],
                }
            )
        eligible_votes = [v for v in votes if v["EligibleLaps"]]
        intervening = sum(v["DriverVote"] == "intervention" for v in eligible_votes)
        eligible_rows = [r for r in rows if r["AssociationStatus"] in ELIGIBLE_MARKER_STATES]
        associated = [r for r in rows if r["AssociationStatus"] == "associated"]
        status = states[consensus_status(intervening, len(eligible_votes), params)]
        result.append(
            {
                **identity,
                **marker,
                "MarkerState": status,
                "TotalLaps": len(rows),
                "EligibleLaps": len(eligible_rows),
                "InterventionLaps": len(associated),
                "BrakingLaps": sum(bool(r.get("HasBraking")) for r in associated),
                "ThrottleReductionLaps": sum(
                    bool(r.get("HasThrottleReduction")) for r in associated
                ),
                "BothInterventionsLaps": sum(
                    bool(r.get("HasBraking") and r.get("HasThrottleReduction")) for r in associated
                ),
                "NoInterventionLaps": sum(
                    r["AssociationStatus"] == "no_detected_intervention" for r in rows
                ),
                "AmbiguousLaps": sum(r["AssociationStatus"] == "ambiguous" for r in rows),
                "InsufficientDataLaps": sum(
                    r["AssociationStatus"] == "insufficient_data" for r in rows
                ),
                "TotalDrivers": len(drivers),
                "EligibleDrivers": len(eligible_votes),
                "InterveningDrivers": intervening,
                "NonInterveningDrivers": len(eligible_votes) - intervening,
                "InterventionRate": intervening / len(eligible_votes) if eligible_votes else None,
                "DriverVotes": votes,
                "Observations": [{f.name: r.get(f.name) for f in MARKER_OBSERVATION} for r in rows],
                "AbstentionReasons": _reasons(
                    rows, [r["AssociationStatus"] for r in rows], ELIGIBLE_MARKER_STATES
                ),
                "Limitations": _limits(rows)
                + (["insufficient_eligible_drivers"] if status == "insufficient_evidence" else []),
            }
        )
    return result


def _boundary(left, right, kind, identity, skipped=(), provisional=(), structural=True):
    return {
        **identity,
        "BoundaryId": f"{kind}:{left['MarkerIndex']}->{right['MarkerIndex']}",
        "BoundaryType": kind,
        "LeftMarkerIndex": left["MarkerIndex"],
        "RightMarkerIndex": right["MarkerIndex"],
        "LeftMarkerLabel": left["MarkerLabel"],
        "RightMarkerLabel": right["MarkerLabel"],
        "SkippedMarkerIndices": list(skipped),
        "ProvisionalSkippedMarkerIndices": list(provisional),
        "IsStructuralBoundary": structural,
        "EvaluationStatus": "not_evaluated" if kind == "wrap" else "eligible",
        "Limitations": ["lap_wrap_not_observed"] if kind == "wrap" else [],
    }


def build_boundaries(markers, marker_states, identity):
    """Mantém adjacências originais; pontes atravessam apenas passagens conhecidas."""
    ordered = sorted(markers, key=lambda m: m["MarkerIndex"])
    states = {r["MarkerIndex"]: r["MarkerState"] for r in marker_states}
    boundaries = []
    for left, right in zip(ordered, ordered[1:], strict=False):
        pair = [states[left["MarkerIndex"]], states[right["MarkerIndex"]]]
        structural = all(s in PARTICIPATING_STATES for s in pair)
        boundary = _boundary(left, right, "adjacent", identity, structural=structural)
        if "insufficient_evidence" in pair:
            boundary["EvaluationStatus"] = "insufficient_evidence"
            boundary["Limitations"].append("insufficient_marker_evidence")
        boundaries.append(boundary)
    # An unknown marker is a barrier: it is deliberately retained in this chain.
    chain = [m for m in ordered if states[m["MarkerIndex"]] != "no_detected_intervention"]
    for left, right in zip(chain, chain[1:], strict=False):
        skipped = [
            m["MarkerIndex"]
            for m in ordered
            if left["MarkerIndex"] < m["MarkerIndex"] < right["MarkerIndex"]
        ]
        if skipped and all(states[m["MarkerIndex"]] in PARTICIPATING_STATES for m in (left, right)):
            boundaries.append(_boundary(left, right, "bridge", identity, skipped))
    if ordered:
        boundaries.append(_boundary(ordered[-1], ordered[0], "wrap", identity, structural=False))
    return boundaries


def intermittent_bridges(markers, marker_states, boundary_consensus, identity):
    """Pontes adicionais quando um intermitente tem fronteira sem suporte."""
    states = {r["MarkerIndex"]: r["MarkerState"] for r in marker_states}
    chain = [
        m
        for m in sorted(markers, key=lambda m: m["MarkerIndex"])
        if states[m["MarkerIndex"]] != "no_detected_intervention"
    ]
    existing = {b["BoundaryId"] for b in boundary_consensus}
    additions = []
    for position, marker in enumerate(chain):
        index = marker["MarkerIndex"]
        if states[index] != "intermittent_intervention" or not 0 < position < len(chain) - 1:
            continue
        adjacent = [
            b
            for b in boundary_consensus
            if b["IsStructuralBoundary"] and index in (b["LeftMarkerIndex"], b["RightMarkerIndex"])
        ]
        if not any(b["BoundaryStatus"] == "insufficient_support" for b in adjacent):
            continue
        left, right = chain[position - 1], chain[position + 1]
        if any(states[m["MarkerIndex"]] not in PARTICIPATING_STATES for m in (left, right)):
            continue
        skipped = [
            m["MarkerIndex"]
            for m in markers
            if left["MarkerIndex"] < m["MarkerIndex"] < right["MarkerIndex"]
        ]
        boundary = _boundary(left, right, "bridge", identity, skipped, [index])
        boundary["Limitations"].append("provisional_intermittent_marker")
        if boundary["BoundaryId"] not in existing:
            additions.append(boundary)
            existing.add(boundary["BoundaryId"])
    return additions


def lap_vote(observation, params):
    """Decisão da volta com evidência assimétrica, reaplicável a outros limiares.

    `separate` exige uma sequência plena válida e sustentada; defeitos em outro
    trecho do intervalo não a apagam. `join` exige mesmo episódio ou cobertura
    integral do intervalo, sem episódio intermediário censurado.
    """
    status = observation["EvidenceStatus"]
    if status != "eligible":
        return status
    duration = effective_full_throttle_duration(observation, params)
    if duration >= params.min_full_throttle_duration_seconds:
        return "separate"
    if observation.get("SameEpisode"):
        return "join"
    if observation.get("CoverageStatus") != "covered":
        return "insufficient_data"
    if observation.get("IneligibleIntermediateEpisodeIds"):
        return "inconclusive"
    return "join"


def aggregate_votes(observations, boundaries, drivers, identity, params):
    """Uma mediana e um voto por piloto, independentemente de seu número de voltas."""
    drivers = _drivers(drivers)
    votes, result = [], []
    for boundary in boundaries:
        common = {field.name: boundary.get(field.name) for field in BOUNDARY_FIELDS}
        definition_limits = boundary.get("DefinitionLimitations", boundary["Limitations"])
        common["DefinitionLimitations"] = definition_limits
        rows = [r for r in observations if r["BoundaryId"] == boundary["BoundaryId"]]
        boundary_votes = []
        for driver in drivers:
            laps = sorted(
                (r for r in rows if r["Driver"] == driver["Driver"]), key=lambda r: r["LapNumber"]
            )
            # A decisão de cada volta depende do limiar: com gaps, um pleno sustentado
            # ainda decide separate, mas a ausência dele não decide join.
            decisions = [lap_vote(r, params) for r in laps]
            eligible = [r for r, d in zip(laps, decisions, strict=True) if d in DECIDED]
            if boundary["EvaluationStatus"] != "eligible":
                eligible = []
            durations = [effective_full_throttle_duration(r, params) for r in eligible]
            raw = [float(r["FullThrottleDurationSeconds"] or 0) for r in eligible]
            midpoint = median(durations) if durations else None
            status = "insufficient_data"
            if boundary["EvaluationStatus"] == "not_evaluated":
                status = "not_evaluated"
            elif midpoint is not None:
                status = (
                    "separate" if midpoint >= params.min_full_throttle_duration_seconds else "join"
                )
            elif laps and all(d == "marker_without_intervention" for d in decisions):
                status = "marker_without_intervention"
            elif any(d == "inconclusive" for d in decisions):
                status = "inconclusive"
            vote = {
                **identity,
                **common,
                **driver,
                "DriverVote": status,
                "TotalLaps": len(laps),
                "EligibleLaps": len(eligible),
                "AbstainedLaps": len(laps) - len(eligible),
                "LapNumbers": [r["LapNumber"] for r in eligible],
                "LapDecisions": [lap_vote(r, params) for r in eligible],
                "FullThrottleDurationsSeconds": raw,
                "EligibleDurationsSeconds": durations,
                "MedianFullThrottleDurationSeconds": median(raw) if raw else None,
                "MedianEligibleDurationSeconds": midpoint,
                "MinEligibleDurationSeconds": min(durations) if durations else None,
                "MaxEligibleDurationSeconds": max(durations) if durations else None,
                "Q25EligibleDurationSeconds": _quantile(durations, 0.25),
                "Q75EligibleDurationSeconds": _quantile(durations, 0.75),
                "AbstentionReasons": _reasons(laps, decisions, DECIDED),
                "Limitations": sorted(
                    set(
                        _limits(laps)
                        + definition_limits
                        + (["single_eligible_lap"] if len(eligible) == 1 else [])
                    )
                ),
            }
            boundary_votes.append(vote)
        valid = [v for v in boundary_votes if v["DriverVote"] in DECIDED]
        separate = sum(v["DriverVote"] == "separate" for v in valid)
        status = consensus_status(separate, len(valid), params)
        if boundary["EvaluationStatus"] == "not_evaluated":
            status = "not_evaluated"
        result.append(
            {
                **identity,
                **common,
                "BoundaryStatus": status,
                "TotalDrivers": len(drivers),
                "EligibleDrivers": len(valid),
                "JoinDrivers": len(valid) - separate,
                "SeparateDrivers": separate,
                "AbstainedDrivers": len(drivers) - len(valid),
                "TotalLaps": len(rows),
                "EligibleLaps": sum(v["EligibleLaps"] for v in valid),
                "AbstainedLaps": sum(v["AbstainedLaps"] for v in boundary_votes),
                "SeparationRate": separate / len(valid) if valid else None,
                "MedianDriverFullThrottleDurationSeconds": median(
                    v["MedianFullThrottleDurationSeconds"] for v in valid
                )
                if valid
                else None,
                "MedianDriverEligibleDurationSeconds": median(
                    v["MedianEligibleDurationSeconds"] for v in valid
                )
                if valid
                else None,
                "AbstentionReasons": _combined_reasons(boundary_votes),
                "Limitations": sorted(
                    set(
                        _limits(boundary_votes)
                        + (
                            ["insufficient_eligible_drivers"]
                            if status == "insufficient_support"
                            else []
                        )
                    )
                ),
            }
        )
        votes.extend(boundary_votes)
    return votes, result


def form_complexes(markers, marker_states, boundary_consensus, identity):
    """Componentes ligados por join; nenhuma fronteira indecidida vira separação."""
    ordered = sorted(markers, key=lambda m: m["MarkerIndex"])
    marker_map = {m["MarkerIndex"]: m for m in ordered}
    states = {m["MarkerIndex"]: m["MarkerState"] for m in marker_states}
    participants = [i for i in marker_map if states[i] in PARTICIPATING_STATES]
    parent = {i: i for i in participants}
    structural = [b for b in boundary_consensus if b["IsStructuralBoundary"]]

    def find(index):
        while parent[index] != index:
            index = parent[index]
        return index

    for boundary in structural:
        left, right = boundary["LeftMarkerIndex"], boundary["RightMarkerIndex"]
        if boundary["BoundaryStatus"] == "join" and left in parent and right in parent:
            a, b = find(left), find(right)
            parent[max(a, b)] = min(a, b)
    groups = {}
    for index in participants:
        groups.setdefault(find(index), []).append(index)
    for index in marker_map:
        if states[index] == "insufficient_evidence":
            groups[index] = [index]

    wrap = next((b for b in boundary_consensus if b["BoundaryType"] == "wrap"), None)
    provisional_indices = {
        index for b in structural for index in b["ProvisionalSkippedMarkerIndices"]
    }
    results = []
    for indices in sorted(groups.values()):
        first, last = min(indices), max(indices)
        members = set(indices)
        internal = [
            b
            for b in structural
            if b["LeftMarkerIndex"] in members and b["RightMarkerIndex"] in members
        ]
        previous = [
            b
            for b in structural
            if b["RightMarkerIndex"] == first and b["LeftMarkerIndex"] not in members
        ]
        following = [
            b
            for b in structural
            if b["LeftMarkerIndex"] == last and b["RightMarkerIndex"] not in members
        ]
        # Prefer the nearest participating neighbor over a diagnostic fallback.
        previous.sort(key=lambda b: b["LeftMarkerIndex"], reverse=True)
        following.sort(key=lambda b: b["RightMarkerIndex"])
        before = previous[0] if previous else (wrap if first == ordered[0]["MarkerIndex"] else None)
        after = (
            following[0] if following else (wrap if last == ordered[-1]["MarkerIndex"] else None)
        )
        limitations = []
        if any(states[i] == "insufficient_evidence" for i in indices):
            limitations.append("insufficient_marker_evidence")
        if any(i in provisional_indices for i in range(first, last + 1)):
            limitations.append("provisional_intermittent_marker")
        if any(b["BoundaryStatus"] != "join" for b in internal):
            limitations.append("conflicting_boundary_evidence")
        if any(
            states[i] in PARTICIPATING_STATES and i not in members
            for i in marker_map
            if first < i < last
        ):
            limitations.append("unresolved_marker_inside_group_span")
        if before is None or before["BoundaryStatus"] != "separate":
            limitations.append("previous_boundary_unresolved")
        if after is None or after["BoundaryStatus"] != "separate":
            limitations.append("next_boundary_unresolved")
        status = "provisional" if limitations else "confirmed"
        results.append(
            {
                **identity,
                "ComplexId": "complex:" + "-".join(map(str, indices)),
                "RowType": "provisional_group" if status == "provisional" else "complex",
                "IdentificationStatus": status,
                "MarkerIndices": indices,
                "MarkerLabels": [marker_map[i]["MarkerLabel"] for i in indices],
                "FirstMarkerIndex": first,
                "LastMarkerIndex": last,
                "MarkerCount": len(indices),
                "InternalBoundaryIds": [b["BoundaryId"] for b in internal],
                "PreviousBoundaryId": before["BoundaryId"] if before else None,
                "NextBoundaryId": after["BoundaryId"] if after else None,
                "PreviousBoundaryStatus": before["BoundaryStatus"]
                if before
                else "insufficient_support",
                "NextBoundaryStatus": after["BoundaryStatus"] if after else "insufficient_support",
                "PreviousComplexId": None,
                "NextComplexId": None,
                "NeighborPassageIndices": [],
                "Limitations": limitations,
            }
        )
    complex_rows = list(results)
    for marker in ordered:
        index = marker["MarkerIndex"]
        if states[index] != "no_detected_intervention":
            continue
        previous = [r for r in complex_rows if r["LastMarkerIndex"] < index]
        following = [r for r in complex_rows if r["FirstMarkerIndex"] > index]
        previous.sort(key=lambda r: r["LastMarkerIndex"], reverse=True)
        following.sort(key=lambda r: r["FirstMarkerIndex"])
        # A passage may lie inside the span of a bridge-joined complex without belonging to it.
        spanning = [r for r in complex_rows if r["FirstMarkerIndex"] < index < r["LastMarkerIndex"]]
        before = spanning[0] if spanning else (previous[0] if previous else None)
        after = spanning[0] if spanning else (following[0] if following else None)
        crossing = [b for b in structural if index in b["SkippedMarkerIndices"]]
        crossing.sort(key=lambda b: (b["RightMarkerIndex"] - b["LeftMarkerIndex"], b["BoundaryId"]))
        bridge = crossing[0] if crossing else None
        for neighbor in (before, after):
            if neighbor and index not in neighbor["NeighborPassageIndices"]:
                neighbor["NeighborPassageIndices"].append(index)
        results.append(
            {
                **identity,
                "ComplexId": f"passage:{index}",
                "RowType": "passage",
                "IdentificationStatus": "no_detected_intervention",
                "MarkerIndices": [index],
                "MarkerLabels": [marker["MarkerLabel"]],
                "FirstMarkerIndex": index,
                "LastMarkerIndex": index,
                "MarkerCount": 1,
                "InternalBoundaryIds": [],
                "PreviousBoundaryId": bridge["BoundaryId"] if bridge else None,
                "NextBoundaryId": bridge["BoundaryId"] if bridge else None,
                "PreviousBoundaryStatus": bridge["BoundaryStatus"] if bridge else "not_evaluated",
                "NextBoundaryStatus": bridge["BoundaryStatus"] if bridge else "not_evaluated",
                "PreviousComplexId": before["ComplexId"] if before else None,
                "NextComplexId": after["ComplexId"] if after else None,
                "NeighborPassageIndices": [],
                "Limitations": [] if bridge else ["passage_boundary_unresolved"],
            }
        )
    return sorted(results, key=lambda r: (r["FirstMarkerIndex"], r["ComplexId"]))
