"""Associe anchors a episódios existentes; mínimos são somente uma ligação auxiliar."""

from f1_analysis.processing.corner_complexes.full_throttle import (
    interval_quality,
    sustained_full_throttle_duration,
)
from f1_analysis.processing.telemetry.car_quality import finite_number
from f1_analysis.processing.telemetry.temporal_validation import CLOCK_EPSILON_SECONDS as EPS


def _distance(time, start, end):
    return max(start - time, time - end, 0.0)


def _offset(time, episode):
    """Deslocamento com sinal: negativo antes do início, zero dentro, positivo após o fim."""
    if time < episode["StartSessionTimeSeconds"] - EPS:
        return time - episode["StartSessionTimeSeconds"]
    if time > episode["EndSessionTimeSeconds"] + EPS:
        return time - episode["EndSessionTimeSeconds"]
    return 0.0


def _neighbors(time, episodes):
    """Episódios imediatamente anterior/posterior ao anchor (auditoria da margem)."""
    before = [e for e in episodes if e["EndSessionTimeSeconds"] < time - EPS]
    after = [e for e in episodes if e["StartSessionTimeSeconds"] > time + EPS]
    previous = max(before, key=lambda e: e["EndSessionTimeSeconds"], default=None)
    following = min(after, key=lambda e: e["StartSessionTimeSeconds"], default=None)
    return {
        "PreviousEpisodeId": previous["EpisodeId"] if previous else None,
        "PreviousEpisodeGapSeconds": time - previous["EndSessionTimeSeconds"] if previous else None,
        "PreviousEpisodeEligible": previous["Eligible"] if previous else None,
        "NextEpisodeId": following["EpisodeId"] if following else None,
        "NextEpisodeGapSeconds": following["StartSessionTimeSeconds"] - time if following else None,
        "NextEpisodeEligible": following["Eligible"] if following else None,
    }


def _after_invalid_car_data(time, context, episodes):
    """Anchor entre o início de um trecho car inválido e o próximo episódio elegível.

    Num congelamento car, as posições também podem congelar e depois se atrasar
    (Roggia/Monza). Até a próxima intervenção observada por completo, o instante do
    anchor não sustenta presença nem ausência de intervenção.
    """
    for run in context["quality"].get("constant_motion_runs", []):
        if run["classification"] != "invalid" or time < run["start_session_seconds"] - EPS:
            continue
        resumed = [
            e["StartSessionTimeSeconds"]
            for e in episodes
            if e["Eligible"] and e["StartSessionTimeSeconds"] >= run["end_session_seconds"] - EPS
        ]
        if time < min(resumed, default=float("inf")) - EPS:
            return True
    return False


def _minimum_links(marker, time, anchors, minima, episodes):
    """Proximidade temporal ao platô observado; não inventa instante no platô."""
    links = {}
    for minimum in minima:
        if minimum.get("MinimumStatus") != "complete":
            continue
        start = minimum.get("PlateauStartSessionTimeSeconds")
        end = minimum.get("PlateauEndSessionTimeSeconds")
        if not finite_number(start) or not finite_number(end):
            continue
        distances = []
        for other in anchors:
            observed = (
                time
                if other["MarkerRowIndex"] == marker["MarkerRowIndex"]
                else other.get("PositionSessionTimeSeconds")
            )
            if finite_number(observed):
                distances.append((other["MarkerRowIndex"], _distance(observed, start, end)))
        if not distances:
            continue
        nearest = min(distance for _, distance in distances)
        winners = [index for index, distance in distances if abs(distance - nearest) <= EPS]
        if winners != [marker["MarkerRowIndex"]]:
            continue
        # Somente episódio vizinho do anchor, sem saltar outra intervenção.
        before = [e for e in episodes if e["EndSessionTimeSeconds"] < time]
        after = [e for e in episodes if e["StartSessionTimeSeconds"] > time]
        neighbors = [
            e
            for e in episodes
            if e["StartSessionTimeSeconds"] <= time <= e["EndSessionTimeSeconds"]
        ]
        if before:
            neighbors.append(max(before, key=lambda e: e["EndSessionTimeSeconds"]))
        if after:
            neighbors.append(min(after, key=lambda e: e["StartSessionTimeSeconds"]))
        for episode in neighbors:
            if (
                episode["StartSessionTimeSeconds"] - EPS <= start
                and end <= episode["EndSessionTimeSeconds"] + EPS
            ):
                links.setdefault(episode["EpisodeId"], []).append(minimum["MinimumNumber"])
    return links


def _match_at(marker, time, anchors, minima, episodes, parameters):
    inside = [
        e["EpisodeId"]
        for e in episodes
        if e["StartSessionTimeSeconds"] - EPS <= time <= e["EndSessionTimeSeconds"] + EPS
    ]
    if inside:
        return inside, "anchor_inside_episode", []
    nearby = [
        e["EpisodeId"]
        for e in episodes
        if _distance(time, e["StartSessionTimeSeconds"], e["EndSessionTimeSeconds"])
        <= parameters.association_margin_seconds + EPS
    ]
    if nearby:
        return nearby, "association_margin", []
    links = _minimum_links(marker, time, anchors, minima, episodes)
    return (
        list(links),
        "via_speed_minimum" if links else "no_episode",
        sorted({n for values in links.values() for n in values}),
    )


def _frozen_from_minima(marker, minima):
    identity = marker["MarkerNumber"], marker["MarkerLetter"]
    for minimum in minima:
        flags = minimum.get("AnchorContextLimitations") or []
        for prefix in ("Previous", "Next"):
            if (
                f"anchor_during_frozen_car_data:{prefix.lower()}" in flags
                and (minimum.get(f"{prefix}CornerNumber"), minimum.get(f"{prefix}CornerLetter"))
                == identity
            ):
                return True
        if "anchor_during_frozen_car_data:within" in flags:
            # Com vários anchors, within não identifica qual está congelado. A
            # cobertura car local abaixo confere individualmente o tempo de cada um.
            within = minimum.get("AnchorsWithinWindow") or []
            for anchor in within if len(within) == 1 else []:
                if (anchor["CornerNumber"], anchor["CornerLetter"]) == identity:
                    return True
    return False


def associate_markers(
    markers,
    anchors,
    minima,
    episodes,
    context,
    parameters,
    *,
    ambiguity_delta_meters=None,
    source_limitations=(),
):
    """Uma linha por marcador/volta, incluindo ausências e candidatos conflitantes."""
    rows = []
    by_episode = {e["EpisodeId"]: e for e in episodes}
    for marker in markers:
        row = {
            **{k: marker[k] for k in ("MarkerIndex", "MarkerLabel")},
            "AssociationStatus": "insufficient_data",
            "AssociationMethod": None,
            "EpisodeId": None,
            "HasBraking": False,
            "HasThrottleReduction": False,
            "EventIds": [],
            "MinimumNumbers": [],
            "CandidateEpisodeIds": [],
            "CandidateSessionTimeSeconds": [],
            "AnchorSessionTimeSeconds": None,
            "AnchorLapTimeSeconds": None,
            "MappingStatus": None,
            "MarkerDistanceMeters": None,
            "EpisodeOffsetSeconds": None,
            "PreviousEpisodeId": None,
            "PreviousEpisodeGapSeconds": None,
            "PreviousEpisodeEligible": None,
            "NextEpisodeId": None,
            "NextEpisodeGapSeconds": None,
            "NextEpisodeEligible": None,
            "Limitations": list(source_limitations) + list(marker.get("MappingLimitations", [])),
        }
        rows.append(row)
        matches = [a for a in anchors if a["MarkerRowIndex"] == marker["MarkerRowIndex"]]
        if len(matches) != 1:
            row["Limitations"].append("missing_or_duplicate_anchor")
            continue
        anchor = matches[0]
        row.update(
            AnchorSessionTimeSeconds=anchor.get("PositionSessionTimeSeconds"),
            AnchorLapTimeSeconds=anchor.get("PositionLapTimeSeconds"),
            MappingStatus=anchor.get("MappingStatus"),
            MarkerDistanceMeters=anchor.get("MarkerDistanceMeters"),
        )
        row["Limitations"].extend(anchor.get("MappingLimitations") or [])
        if source_limitations or marker.get("MappingLimitations"):
            continue
        time = row["AnchorSessionTimeSeconds"]
        if not finite_number(time) or anchor.get("MappingStatus") == "unmapped":
            row["Limitations"].append("unavailable_anchor_time")
            continue
        row.update(_neighbors(time, episodes))
        blockers = {
            "anchor_data_gap",
            "distant_observed_anchor",
            "shared_position_sample",
            "candidate_pool_limited",
            "no_ordered_assignment",
        }
        if blockers.intersection(row["Limitations"]):
            row["Limitations"].append("anchor_quality_insufficient")
            continue
        if _frozen_from_minima(marker, minima):
            row["Limitations"].append("anchor_during_frozen_car_data")
            continue
        if _after_invalid_car_data(time, context, episodes):
            row["Limitations"].append("anchor_after_invalid_car_data")
            continue
        candidates = [
            c
            for c in anchor.get("CandidatePositions", [])
            if finite_number(c.get("OrderedCostIncreaseMeters"))
        ]
        if ambiguity_delta_meters is None:
            candidates = sorted(candidates, key=lambda c: c["OrderedCostIncreaseMeters"])[
                : anchor.get("PlausibleCandidateCount", 0)
            ]
        else:
            candidates = [
                c
                for c in candidates
                if c["OrderedCostIncreaseMeters"] <= ambiguity_delta_meters + EPS
            ]
        times = sorted(
            {
                float(time),
                *(
                    float(c["SessionTimeSeconds"])
                    for c in candidates
                    if finite_number(c.get("SessionTimeSeconds"))
                ),
            }
        )
        row["CandidateSessionTimeSeconds"] = times
        quality = [
            interval_quality(
                context,
                t - parameters.association_margin_seconds,
                t + parameters.association_margin_seconds,
                parameters,
            )
            for t in times
        ]
        if any(q["CoverageStatus"] != "covered" for q in quality):
            row["Limitations"].extend(sorted({flag for q in quality for flag in q["Limitations"]}))
            row["Limitations"].append("insufficient_anchor_neighborhood")
            continue
        chosen, method, numbers = _match_at(marker, time, anchors, minima, episodes, parameters)
        alternatives = [
            _match_at(marker, t, anchors, minima, episodes, parameters)[0] for t in times
        ]
        possible = sorted({e for values in alternatives for e in values})
        row.update(AssociationMethod=method, MinimumNumbers=numbers, CandidateEpisodeIds=possible)
        if len(possible) > 1 or len(chosen) > 1 or (not chosen and possible):
            row["AssociationStatus"] = "ambiguous"
            row["Limitations"].append("candidate_episode_conflict")
            continue
        if not chosen:
            preceding = [e for e in episodes if e["EndSessionTimeSeconds"] < time]
            censored = max(preceding, key=lambda e: e["EndSessionTimeSeconds"], default=None)
            if censored is not None and not censored["Eligible"]:
                # Ausência de episódio só vira passagem se houver retorno sustentado
                # observado entre a censura e o anchor; caso contrário, dado perdido.
                observed = sustained_full_throttle_duration(
                    context, censored["EndSessionTimeSeconds"], time, parameters
                )
                if observed < parameters.min_full_throttle_duration_seconds:
                    row["Limitations"].append("censored_episode_without_sustained_return")
                    continue
                row["Limitations"].append("no_association_after_censored_episode")
            row["AssociationStatus"] = "no_detected_intervention"
            continue
        episode = by_episode[chosen[0]]
        row.update(
            EpisodeId=episode["EpisodeId"],
            EpisodeOffsetSeconds=_offset(time, episode),
            EventIds=episode["EventIds"],
            HasBraking=episode["HasBraking"],
            HasThrottleReduction=episode["HasThrottleReduction"],
        )
        row["Limitations"].extend(episode["Limitations"])
        if not episode["Eligible"]:
            row["Limitations"].append("ineligible_episode")
            continue
        row["AssociationStatus"] = "associated"
        if any(not values for values in alternatives):
            row["Limitations"].append("candidate_without_episode")
    for row in rows:
        row["Limitations"] = sorted(set(row["Limitations"]))
    return rows
