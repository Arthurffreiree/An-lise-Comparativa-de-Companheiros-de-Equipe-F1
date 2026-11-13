"""Associação por volta da 5.4 (somente em memória; não lê nem grava artefatos).

Base: junção evento → episódio 5.3A (EventIds persistidos no recibo) → passagem 5.3B
(OperationalEpisodeIds). As regras novas são poucas e conservadoras:

- eventos com tokens de exclusão da 4.x ficam sem atribuição (o horário é artefato);
- episódio candidato elegível entra na passagem cuja janela operacional não está separada
  dele por pleno sustentado (critério da 5.3A); contíguo a duas passagens fica ambíguo;
- evento fora de qualquer episódio só é atribuído se contido em uma única janela operacional;
- overlap segue a frenagem relacionada quando ela tem passagem única;
- frenagem só com acelerador pleno (auditoria da 5.3A) recebe limitação de confiabilidade;
- mínimo: janela operacional única; sem janela operacional, janela local somente quando a
  5.3B determinou a ausência de intervenção própria (insufficient_data não vira "sem
  intervenção": o mínimo fica unassigned com a passagem candidata).

Nada é desempatado por ordem, rótulo, número de marcadores ou ponto médio.
"""

from collections import Counter

from f1_analysis.processing.corner_complexes.full_throttle import (
    interval_quality,
    sustained_full_throttle_duration,
)
from f1_analysis.processing.telemetry.car_quality import METRIC_EXCLUSION_TOKENS, finite_number
from f1_analysis.processing.telemetry.temporal_validation import CLOCK_EPSILON_SECONDS as EPS

SUSPECT_BRAKING = "braking_only_at_full_throttle"
# Ausência de intervenção própria determinada pela 5.3B (não inclui insufficient_data).
LOCAL_WINDOW_STATUSES = ("not_detected", "shared_with_neighbor")
CATEGORY_FIELDS = {
    "braking": "BrakingEventIds",
    "throttle_reduction": "ThrottleReductionEventIds",
    "throttle_recovery": "ThrottleRecoveryEventIds",
    "coasting": "CoastingEventIds",
    "brake_throttle_overlap": "BrakeThrottleOverlapEventIds",
}


def _decision(status, *, complex_id=None, candidates=(), method=None, reason=None, limits=()):
    return {
        "AssignedComplexId": complex_id,
        "CandidateComplexIds": sorted(candidates),
        "AssignmentStatus": status,
        "AssignmentMethod": method,
        "AssignmentReason": reason,
        "AssignmentLimitations": sorted(set(limits)),
    }


def _windows(passages):
    """Janelas operacionais observadas (início da intervenção → retorno ao pleno)."""
    windows = {}
    for passage in passages:
        start = passage["OperationalStartLatestSessionTimeSeconds"]
        end = passage["FullThrottleReturnLatestSessionTimeSeconds"]
        if passage["OperationalEpisodeIds"] and finite_number(start) and finite_number(end):
            windows[passage["ComplexId"]] = (start, end)
    return windows


def _local_windows(passages, statuses):
    """Janelas locais (anchors ±1 s) de passagens sem janela operacional própria.

    Só são evidência quando a 5.3B determinou a ausência de intervenção própria
    (LOCAL_WINDOW_STATUSES). Em insufficient_data, os anchors e a janela podem estar
    comprometidos, e a passagem não pode virar "sem intervenção". A cobertura não filtra a
    associação: a qualidade do mínimo fica em MinimumEligible.
    """
    windows = {}
    for passage in passages:
        start = passage["LocalStartSessionTimeSeconds"]
        end = passage["LocalEndSessionTimeSeconds"]
        if (
            not passage["OperationalEpisodeIds"]
            and passage["InterventionStatus"] in statuses
            and finite_number(start)
            and finite_number(end)
        ):
            windows[passage["ComplexId"]] = (start, end)
    return windows


def _containing(windows, start, end):
    return {cid for cid, (lo, hi) in windows.items() if lo - EPS <= start and end <= hi + EPS}


def _contiguity(episode, windows, load_context, params):
    """Passagens cuja janela operacional não está separada do episódio por pleno sustentado."""
    start, end = episode["StartSessionTimeSeconds"], episode["EndSessionTimeSeconds"]
    if not windows:
        return set(), None, "no_operational_window_in_lap"
    inside = _containing(windows, start, end)
    if inside:
        return inside, "inside_operational_window", None
    before = {cid: hi for cid, (_, hi) in windows.items() if hi <= start + EPS}
    after = {cid: lo for cid, (lo, _) in windows.items() if lo >= end - EPS}
    sides = []
    if before:
        edge = max(before.values())
        sides.append(({c for c, hi in before.items() if abs(hi - edge) <= EPS}, edge, start))
    if after:
        edge = min(after.values())
        sides.append(({c for c, lo in after.items() if abs(lo - edge) <= EPS}, end, edge))
    found, unverifiable = set(), False
    context = load_context()
    for ids, lo, hi in sides:
        if sustained_full_throttle_duration(context, lo, hi, params) >= (
            params.min_full_throttle_duration_seconds
        ):
            continue
        # Sem pleno sustentado observado: só vale como contiguidade se o trecho estiver coberto.
        if interval_quality(context, lo, hi, params)["CoverageStatus"] != "covered":
            unverifiable = True
            continue
        found |= ids
    if found:
        return found, "contiguous_candidate_episode", None
    reason = "contiguity_not_verifiable" if unverifiable else "separated_by_sustained_full_throttle"
    return set(), None, reason


def _event_decision(event, record, episode_ids, episodes, owners, contiguity, windows):
    if event["EventExcluded"]:
        return _decision("unassigned", reason="excluded_event")
    if record is None:
        return _decision("unassigned", reason="missing_5_3a_event_record")
    if not episode_ids:
        start, end = record["StartSessionTimeSeconds"], record["EndSessionTimeSeconds"]
        if not finite_number(start) or not finite_number(end):
            return _decision("unassigned", reason="missing_event_interval")
        inside = _containing(windows, start, end)
        if len(inside) == 1:
            return _decision(
                "assigned",
                complex_id=next(iter(inside)),
                candidates=inside,
                method="inside_operational_window",
            )
        if inside:
            return _decision("ambiguous", candidates=inside, reason="multiple_operational_windows")
        return _decision("unassigned", reason="outside_operational_windows")
    candidates, reasons = {}, []
    limits = ["event_in_multiple_episodes"] if len(episode_ids) > 1 else []
    for episode_id in episode_ids:
        owned = owners.get(episode_id, set())
        if owned:
            for complex_id in owned:
                candidates.setdefault(complex_id, "via_operational_episode")
            if len(owned) > 1:
                reasons.append("disputed_episode")
        elif not episodes[episode_id]["Eligible"]:
            reasons.append("ineligible_episode")
        else:
            found, method, reason = contiguity[episode_id]
            for complex_id in found:
                candidates.setdefault(complex_id, method)
            if not found:
                reasons.append(reason)
            elif len(found) > 1:
                reasons.append("contiguous_to_multiple_passages")
    if len(candidates) == 1:
        complex_id, method = next(iter(candidates.items()))
        return _decision(
            "assigned", complex_id=complex_id, candidates=candidates, method=method, limits=limits
        )
    if candidates:
        reason = next(
            (r for r in ("disputed_episode", "contiguous_to_multiple_passages") if r in reasons),
            "episodes_in_different_passages",
        )
        return _decision("ambiguous", candidates=candidates, reason=reason, limits=limits)
    return _decision("unassigned", reason=reasons[0] if reasons else "no_candidate_passage")


def _minimum_decision(minimum, windows, local_windows, undetermined):
    time = minimum.get("PlateauStartSessionTimeSeconds")
    if not finite_number(time):
        return _decision("unassigned", reason="missing_plateau_time")
    inside = _containing(windows, time, time)
    if len(inside) == 1:
        return _decision(
            "assigned",
            complex_id=next(iter(inside)),
            candidates=inside,
            method="inside_operational_window",
        )
    if inside:
        return _decision("ambiguous", candidates=inside, reason="multiple_operational_windows")
    local = _containing(local_windows, time, time)
    if len(local) == 1:
        return _decision(
            "assigned", complex_id=next(iter(local)), candidates=local, method="inside_local_window"
        )
    if local:
        return _decision("ambiguous", candidates=local, reason="multiple_local_windows")
    pending = _containing(undetermined, time, time)
    if pending:
        # A passagem candidata fica registrada, mas a intervenção dela não foi determinada.
        return _decision(
            "unassigned", candidates=pending, reason="intervention_undetermined_passage"
        )
    return _decision("unassigned", reason="outside_windows")


def associate_lap(*, identity, events, minima, audit, passages, load_context, params):
    """Atribuições de eventos e mínimos da volta e o resumo por passagem."""
    episodes = {e["EpisodeId"]: e for e in audit["episodes"]}
    records = {r["EventId"]: r for r in audit["episode_audit"]["event_records"]}
    # Freio só a pleno nunca inicia episódio na 5.3A; aqui apenas fica marcado para a etapa 6.
    suspect = {e["EventId"] for e in audit["episode_audit"].get("full_throttle_braking_events", [])}
    episode_ids = {}
    for episode in audit["episodes"]:
        for event_id in episode["EventIds"]:
            episode_ids.setdefault(event_id, []).append(episode["EpisodeId"])
    owners = {}
    for passage in passages:
        for episode_id in passage["OperationalEpisodeIds"]:
            owners.setdefault(episode_id, set()).add(passage["ComplexId"])
    windows = _windows(passages)
    contiguity = {
        e["EpisodeId"]: _contiguity(e, windows, load_context, params)
        for e in audit["episodes"]
        if e["Eligible"] and e["EpisodeId"] not in owners
    }
    event_rows = []
    for event in events:
        decision = _event_decision(
            event,
            records.get(event["EventId"]),
            sorted(episode_ids.get(event["EventId"], [])),
            episodes,
            owners,
            contiguity,
            windows,
        )
        if event["EventId"] in suspect:
            decision["AssignmentLimitations"] = sorted(
                {*decision["AssignmentLimitations"], SUSPECT_BRAKING}
            )
        event_rows.append(
            {**identity, **event, "EpisodeIds": sorted(episode_ids.get(event["EventId"], []))}
            | decision
        )
    # Overlap segue a frenagem relacionada (relação explícita da 4.2), sem duplicá-la.
    by_id = {row["EventId"]: row for row in event_rows}
    for row in event_rows:
        brake = by_id.get(row["RelatedBrakeEventId"] or "")
        if row["EventType"] != "brake_throttle_overlap" or brake is None:
            continue
        if brake["AssignmentStatus"] != "assigned":
            continue
        target = brake["AssignedComplexId"]
        if row["AssignmentStatus"] == "assigned" and row["AssignedComplexId"] != target:
            candidates = {row["AssignedComplexId"], target}
            row.update(
                _decision(
                    "ambiguous",
                    candidates=candidates,
                    reason="related_braking_in_other_passage",
                    limits=row["AssignmentLimitations"],
                )
            )
        elif row["AssignmentStatus"] == "unassigned" and row["AssignmentReason"] != (
            "excluded_event"
        ):
            row.update(
                _decision(
                    "assigned",
                    complex_id=target,
                    candidates={target},
                    method="via_related_braking",
                    limits=[*row["AssignmentLimitations"], row["AssignmentReason"]],
                )
            )
    local_windows = _local_windows(passages, LOCAL_WINDOW_STATUSES)
    undetermined = _local_windows(passages, ("insufficient_data",))
    minimum_rows = [
        {**identity, **minimum} | _minimum_decision(minimum, windows, local_windows, undetermined)
        for minimum in minima
    ]
    passage_rows = []
    for passage in sorted(passages, key=lambda p: p["RecordOrder"]):
        complex_id = passage["ComplexId"]
        assigned = [
            r
            for r in event_rows
            if r["AssignmentStatus"] == "assigned" and r["AssignedComplexId"] == complex_id
        ]
        ambiguous = [
            r
            for r in event_rows
            if r["AssignmentStatus"] == "ambiguous" and complex_id in r["CandidateComplexIds"]
        ]
        assigned_minima = [
            m
            for m in minimum_rows
            if m["AssignmentStatus"] == "assigned" and m["AssignedComplexId"] == complex_id
        ]
        ambiguous_minima = [
            m
            for m in minimum_rows
            if m["AssignmentStatus"] == "ambiguous" and complex_id in m["CandidateComplexIds"]
        ]
        lists = {
            field: [
                r["EventId"]
                for r in sorted(assigned, key=lambda r: r["EventNumber"])
                if r["EventType"] == kind
            ]
            for kind, field in CATEGORY_FIELDS.items()
        }
        methods = Counter(r["AssignmentMethod"] for r in assigned)
        limits = []
        if ambiguous:
            limits.append("ambiguous_events_present")
        if ambiguous_minima:
            limits.append("ambiguous_minima_present")
        if methods["contiguous_candidate_episode"]:
            limits.append("events_via_contiguous_candidate_episode")
        if methods["via_related_braking"]:
            limits.append("events_via_related_braking")
        if any(SUSPECT_BRAKING in r["AssignmentLimitations"] for r in assigned):
            limits.append(f"{SUSPECT_BRAKING}_present")
        if any(
            m["AssignmentReason"] == "intervention_undetermined_passage"
            and complex_id in m["CandidateComplexIds"]
            for m in minimum_rows
        ):
            limits.append("minima_in_undetermined_local_window")
        passage_rows.append(
            {
                **identity,
                **{
                    key: passage[key]
                    for key in (
                        "RecordOrder",
                        "ComplexId",
                        "RowType",
                        "IdentificationStatus",
                        "PassageQualityStatus",
                        "InterventionStatus",
                    )
                },
                **lists,
                "MinimumNumbers": sorted(m["MinimumNumber"] for m in assigned_minima),
                "AmbiguousEventIds": [
                    r["EventId"] for r in sorted(ambiguous, key=lambda r: r["EventNumber"])
                ],
                "AmbiguousMinimumNumbers": sorted(m["MinimumNumber"] for m in ambiguous_minima),
                "AssignedEventCount": len(assigned),
                "EligibleAssignedEventCount": sum(r["EventEligible"] for r in assigned),
                "AmbiguousEventCount": len(ambiguous),
                "AssignedMinimumCount": len(assigned_minima),
                "EligibleAssignedMinimumCount": sum(m["MinimumEligible"] for m in assigned_minima),
                "AmbiguousMinimumCount": len(ambiguous_minima),
                "AssociationLimitations": limits,
            }
        )
    lap_audit = {
        **identity,
        "contiguity": [
            {
                "EpisodeId": episode_id,
                "Passages": sorted(found),
                "Method": method,
                "Reason": reason,
            }
            for episode_id, (found, method, reason) in sorted(contiguity.items())
        ],
        "disputed_episodes": sorted(e for e, owned in owners.items() if len(owned) > 1),
    }
    return event_rows, minimum_rows, passage_rows, lap_audit


def normalize_events(braking, throttle):
    """Identidade "<EventType>:<EventNumber>" e campos originais, sem recalcular nada."""
    rows = []
    for event in braking:
        rows.append(_event(event, "braking_events", "braking", "Brake"))
    for event in throttle:
        rows.append(_event(event, "throttle_events", event["EventType"], "Event"))
    return rows


def normalize_minima(minima):
    """Valores originais da 5.2; elegibilidade separada da associação."""
    return [
        {
            key: minimum.get(key)
            for key in (
                "MinimumNumber",
                "MinSpeedKmh",
                "ProminenceKmh",
                "ProminenceClass",
                "MinimumStatus",
                "PlateauStartSessionTimeSeconds",
                "PlateauEndSessionTimeSeconds",
            )
        }
        | {
            "MinimumLimitations": list(minimum.get("MinimumLimitations") or []),
            "MinimumEligible": minimum.get("MinimumStatus") == "complete",
        }
        for minimum in minima
    ]


def _event(event, product, kind, prefix):
    limits = [flag for flag in (event.get("EventLimitations") or "").split(";") if flag]
    excluded = any(token in limits for token in METRIC_EXCLUSION_TOKENS)
    related = event.get("RelatedBrakeEventNumber")
    return {
        "SourceProduct": product,
        "EventType": kind,
        "EventNumber": event["EventNumber"],
        "EventId": f"{kind}:{event['EventNumber']}",
        "EventStatus": event.get("EventStatus"),
        "EventLimitations": limits,
        "EventExcluded": excluded,
        "EventEligible": not excluded and event.get("EventStatus") == "complete",
        "StartEarliestSessionTimeSeconds": event.get(f"{prefix}StartEarliestSessionTimeSeconds"),
        "StartLatestSessionTimeSeconds": event.get(f"{prefix}StartLatestSessionTimeSeconds"),
        "EndEarliestSessionTimeSeconds": event.get(f"{prefix}EndEarliestSessionTimeSeconds"),
        "EndLatestSessionTimeSeconds": event.get(f"{prefix}EndLatestSessionTimeSeconds"),
        "RelatedBrakeEventId": f"braking:{related}" if related is not None else None,
        "OverlapOperationalSampleCount": event.get("OverlapOperationalSampleCount"),
    }
