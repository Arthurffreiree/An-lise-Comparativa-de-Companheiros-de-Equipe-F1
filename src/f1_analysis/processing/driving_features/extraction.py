"""Features da Etapa 6 por passagem (somente em memória; não lê nem grava artefatos).

Cada feature traz valor e status; as temporais trazem também o bracket Min/Max. O status
explica toda ausência com um vocabulário fixo, e nenhum valor ausente é preenchido (sem zero,
média ou imputação). As associações são as da 5.4 e as janelas, as da 5.3B; os valores vêm dos
produtos originais (4.1, 4.2, 5.1, 5.2) e, para a Speed nos anchors, das amostras car válidas.
"""

from bisect import bisect_left

from f1_analysis.processing.complex_regions.windows import _anchor
from f1_analysis.processing.telemetry.car_quality import finite_number
from f1_analysis.processing.telemetry.temporal_validation import CLOCK_EPSILON_SECONDS as EPS

from .schema import AVAILABLE

SUSPECT = "braking_only_at_full_throttle"
UNRESOLVED = "shared_episode_unresolved"
KNOWN_BRAKE_STATUSES = ("observed_braking", "no_braking_observed")


def _empty(name, status):
    return {
        f"{name}Seconds": None,
        f"{name}MinSeconds": None,
        f"{name}MaxSeconds": None,
        f"{name}Status": status,
    }


def _bracket(name, lo, hi):
    """Estimativa central pelos pontos médios; os limites vêm das observações."""
    return {
        f"{name}Seconds": (lo + hi) / 2,
        f"{name}MinSeconds": lo,
        f"{name}MaxSeconds": hi,
        f"{name}Status": AVAILABLE,
    }


def _suspect(event):
    return SUSPECT in event["AssignmentLimitations"]


def _mine(row, complex_id):
    return row["AssignmentStatus"] == "assigned" and row["AssignedComplexId"] == complex_id


def _candidate(row, complex_id):
    return row["AssignmentStatus"] == "ambiguous" and complex_id in row["CandidateComplexIds"]


def _overlaps(event, lo, hi):
    """Intervalo observado do evento (bracket externo, se houver) toca [lo, hi]."""
    start = event["StartEarliestSessionTimeSeconds"]
    if not finite_number(start):
        start = event["StartLatestSessionTimeSeconds"]
    end = event["EndLatestSessionTimeSeconds"]
    if not finite_number(end):
        end = event["EndEarliestSessionTimeSeconds"]
    return finite_number(start) and finite_number(end) and end >= lo - EPS and start <= hi + EPS


def _ids(events):
    return [e["EventId"] for e in sorted(events, key=lambda e: e["EventNumber"])]


def speed_samples(context, frame, car_quality):
    """Amostras car válidas (máscara da 5.3A) com Speed finita, ordenadas no tempo.

    Também saem as pontas dos saltos implausíveis de Speed do recibo 4.1, porque não se sabe
    qual dos dois valores está errado. Sem relógio válido ou sem auditoria de qualidade, None.
    """
    if not context["clock_valid"] or "car_quality_unavailable" in context["limitations"]:
        return None
    steps = {
        index
        for step in (car_quality or {}).get("implausible_speed_steps", [])
        for index in (step["first_raw_row_index"], step["last_raw_row_index"])
    }
    samples = []
    for sample in context["samples"]:
        if not sample["valid"] or sample["raw_index"] in steps:
            continue
        speed = frame.at[sample["raw_index"], "Speed"]
        if finite_number(speed):
            samples.append((sample["time"], float(speed), sample["raw_index"]))
    return sorted(samples)


def associated_minimum(complex_id, minima):
    assigned = [m for m in minima if _mine(m, complex_id)]
    eligible = [m for m in assigned if m["MinimumEligible"] and finite_number(m["MinSpeedKmh"])]
    if eligible:
        best = min(eligible, key=lambda m: (m["MinSpeedKmh"], m["MinimumNumber"]))
        return {
            "AssociatedMinSpeedKmh": float(best["MinSpeedKmh"]),
            "AssociatedMinSpeedStatus": AVAILABLE,
            "AssociatedMinimumNumber": best["MinimumNumber"],
            "AssociatedMinimumNumbers": sorted(m["MinimumNumber"] for m in eligible),
        }
    if any(_candidate(m, complex_id) for m in minima):
        status = "ambiguous_assignment"
    elif assigned:
        status = "ineligible_minimum"
    elif any(
        m["AssignmentReason"] == "intervention_undetermined_passage"
        and complex_id in m["CandidateComplexIds"]
        for m in minima
    ):
        status = "insufficient_data"
    else:
        status = "no_assigned_minimum"
    return {
        "AssociatedMinSpeedKmh": None,
        "AssociatedMinSpeedStatus": status,
        "AssociatedMinimumNumber": None,
        "AssociatedMinimumNumbers": [],
    }


def anchor_speed(passage, infos, samples, params):
    """Menor Speed entre as amostras válidas mais próximas dos anchors do registro.

    Sem interpolação: só vale a amostra observada a até max_anchor_speed_delta_seconds. Para o
    valor ser comparável entre voltas, todos os anchors do registro precisam ter amostra; e a
    passagem não pode ser insufficient_data na 5.3B, porque perto de trechos congelados a
    amostra válida mais próxima não representa o marcador (ex.: Roggia congelada em Monza).
    """
    times = [s[0] for s in samples or []]
    found, deltas, usable = [], [], 0
    for index, info in infos:
        if not info["usable"]:
            continue
        usable += 1
        if not samples:
            continue
        k = bisect_left(times, info["time"])
        delta, j = min((abs(times[j] - info["time"]), j) for j in (k - 1, k) if 0 <= j < len(times))
        deltas.append(delta)
        if delta <= params.max_anchor_speed_delta_seconds + EPS:
            found.append((samples[j][1], index, delta))
    row = {
        "AnchorSpeedKmh": None,
        "AnchorSpeedMarkerIndex": None,
        "AnchorCount": len(passage["MarkerIndices"]),
        "AnchorUsableCount": len(found),
        "AnchorSpeedMaxDeltaSeconds": None,
    }
    if passage["PassageQualityStatus"] == "insufficient_data":
        row["AnchorSpeedStatus"] = "insufficient_data"
    elif not usable:
        row["AnchorSpeedStatus"] = "no_usable_anchor"
    elif samples is None:
        row["AnchorSpeedStatus"] = "insufficient_data"
    elif not found:
        row["AnchorSpeedStatus"] = "no_valid_car_sample"
    elif len(found) < row["AnchorCount"]:
        row["AnchorSpeedStatus"] = "partial_anchor_coverage"
    else:
        speed, index, _ = min(found)
        row.update(
            AnchorSpeedKmh=speed,
            AnchorSpeedStatus=AVAILABLE,
            AnchorSpeedMarkerIndex=index,
            AnchorSpeedMaxDeltaSeconds=max(d for *_, d in found),
        )
    return row, deltas


def brake_observed(passage, complex_id, events):
    """True/False/None (Unknown) e o motivo, com as frenagens que sustentam a decisão."""
    braking = [e for e in events if e["EventType"] == "braking"]
    reliable = [
        e for e in braking if _mine(e, complex_id) and e["EventEligible"] and not _suspect(e)
    ]
    # Frenagens não atribuídas que podem pertencer à passagem: as que tocam a referência. Um
    # lado da referência fica ausente quando o anchor vizinho é bloqueado; nele vale o limite
    # da janela local (sempre contida na referência), com limitação registrada.
    lo = passage["ReferenceStartSessionTimeSeconds"]
    hi = passage["ReferenceEndSessionTimeSeconds"]
    fallback = not (finite_number(lo) and finite_number(hi))
    if not finite_number(lo):
        lo = passage["LocalStartSessionTimeSeconds"]
    if not finite_number(hi):
        hi = passage["LocalEndSessionTimeSeconds"]
    bounded = finite_number(lo) and finite_number(hi)
    nearby = [
        e
        for e in braking
        if e["AssignmentStatus"] == "unassigned" and bounded and _overlaps(e, lo, hi)
    ]
    suspects = [e for e in braking if _suspect(e) and (_mine(e, complex_id) or e in nearby)]
    context = {
        "reliable": reliable,
        "nearby": nearby,
        "suspects": suspects,
        "local_fallback": fallback and bounded,
    }
    if reliable:
        return True, "observed_braking", context
    intervention = passage["InterventionStatus"]
    if (
        passage["PassageQualityStatus"] == "insufficient_data"
        or intervention == "insufficient_data"
        or not bounded
    ):
        status = "insufficient_data"
    elif intervention == "shared_with_neighbor":
        status = "shared_with_neighbor"
    elif UNRESOLVED in passage["QualityLimitations"] or any(
        _candidate(e, complex_id) for e in events
    ):
        status = "ambiguous_assignment"
    elif any(_mine(e, complex_id) and not _suspect(e) for e in braking):
        status = "ineligible_braking"
    elif any(not _suspect(e) for e in nearby):
        status = "unassigned_braking_in_reference"
    elif suspects:
        status = "suspect_braking_only"
    elif passage["LeftCensored"] or passage["RightCensored"]:
        status = "censored"
    elif intervention in ("observed", "not_detected"):
        return False, "no_braking_observed", context
    else:
        status = "insufficient_data"
    return None, status, context


def brake_duration(observed, complex_id, events, context, durations):
    """Soma dos brackets 4.1 das frenagens confiáveis; total incerto fica null."""
    if observed is False:
        return _empty("BrakeDuration", "not_applicable_no_braking")
    if observed is None:
        return _empty("BrakeDuration", "brake_status_unknown")
    braking = [e for e in events if e["EventType"] == "braking"]
    if any(_candidate(e, complex_id) for e in braking):
        return _empty("BrakeDuration", "ambiguous_assignment")
    if any(_mine(e, complex_id) and not _suspect(e) and not e["EventEligible"] for e in braking):
        return _empty("BrakeDuration", "ineligible_event")
    if any(not _suspect(e) for e in context["nearby"]):
        return _empty("BrakeDuration", "unassigned_braking_in_reference")
    bounds = [durations.get(e["EventNumber"]) for e in context["reliable"]]
    if any(b is None or not (finite_number(b[0]) and finite_number(b[1])) for b in bounds):
        return _empty("BrakeDuration", "not_delimited")
    return _bracket("BrakeDuration", sum(b[0] for b in bounds), sum(b[1] for b in bounds))


def lift_min_throttle(observed, passage, complex_id, events, throttle):
    """Menor ThrottleMinPercent (4.2) das reduções atribuídas, só sem frenagem observada."""
    empty = {"LiftMinThrottlePct": None, "LiftEventIds": []}
    if observed is True:
        return {**empty, "LiftMinThrottleStatus": "not_applicable_braking_present"}
    if observed is None:
        return {**empty, "LiftMinThrottleStatus": "brake_status_unknown"}
    reductions = [
        e for e in events if e["EventType"] == "throttle_reduction" and _mine(e, complex_id)
    ]
    if not reductions:
        status = (
            "no_detected_lift"
            if passage["InterventionStatus"] == "not_detected"
            else "insufficient_data"
        )
        return {**empty, "LiftMinThrottleStatus": status}
    if not all(e["EventEligible"] for e in reductions):
        return {**empty, "LiftMinThrottleStatus": "ineligible_event"}
    values = [throttle.get(("throttle_reduction", e["EventNumber"]), {}) for e in reductions]
    values = [v.get("ThrottleMinPercent") for v in values]
    if not all(finite_number(v) and 0 <= v <= 100 for v in values):
        return {**empty, "LiftMinThrottleStatus": "insufficient_data"}
    return {
        "LiftMinThrottlePct": float(min(values)),
        "LiftMinThrottleStatus": AVAILABLE,
        "LiftEventIds": _ids(reductions),
    }


def _window_status(passage):
    """Motivo comum das features da janela operacional; None se a janela é utilizável."""
    intervention = passage["InterventionStatus"]
    if intervention == "not_detected":
        return "not_applicable_no_intervention"
    if intervention == "shared_with_neighbor":
        return "shared_with_neighbor"
    if intervention != "observed" or not passage["OperationalEpisodeIds"]:
        return "insufficient_data"
    if UNRESOLVED in passage["QualityLimitations"]:
        return "ambiguous_assignment"
    return None


def _contiguous(passage, complex_id, events):
    """Episódios atribuídos pela contiguidade da 5.4 antes e depois da janela da 5.3B."""
    start = passage["OperationalStartLatestSessionTimeSeconds"]
    end = passage["FullThrottleReturnLatestSessionTimeSeconds"]
    linked = [
        e
        for e in events
        if _mine(e, complex_id)
        and e["AssignmentMethod"] == "contiguous_candidate_episode"
        and finite_number(e["StartLatestSessionTimeSeconds"])
    ]
    before = finite_number(start) and any(
        e["StartLatestSessionTimeSeconds"] < start - EPS for e in linked
    )
    after = finite_number(end) and any(
        e["StartLatestSessionTimeSeconds"] >= end - EPS for e in linked
    )
    return before, after


def start_offset(passage, first_anchor, before):
    """Início da janela operacional da 5.3B (definição corrigida da 5.3A) menos o 1º anchor."""
    status = _window_status(passage)
    if status is None:
        lo = passage["OperationalStartEarliestSessionTimeSeconds"]
        hi = passage["OperationalStartLatestSessionTimeSeconds"]
        if passage["LeftCensored"]:
            status = "censored"
        elif before:
            status = "contiguous_intervention_before_window"
        elif not first_anchor["usable"]:
            status = "first_anchor_unusable"
        elif not (finite_number(lo) and finite_number(hi)):
            status = "not_delimited"
        else:
            anchor = first_anchor["time"]
            return _bracket("InterventionStartOffset", lo - anchor, hi - anchor)
    return _empty("InterventionStartOffset", status)


def recovery_time(passage, complex_id, events, throttle):
    """TimeToFullThrottle (4.2) da recuperação cujo retorno encerra a janela da 5.3B."""
    extra = {"RecoveryEventId": None, "RecoveryFullThrottleStatus": None}
    status = _window_status(passage)
    if status is None and passage["RightCensored"]:
        status = "censored"
    lo = passage["FullThrottleReturnEarliestSessionTimeSeconds"]
    hi = passage["FullThrottleReturnLatestSessionTimeSeconds"]
    if status is None and not (finite_number(lo) and finite_number(hi)):
        status = "not_delimited"
    if status is not None:
        return {**_empty("RecoveryTime", status), **extra}
    recoveries = [e for e in events if e["EventType"] == "throttle_recovery"]
    finals = [
        e
        for e in recoveries
        if _mine(e, complex_id)
        and finite_number(e["EndEarliestSessionTimeSeconds"])
        and finite_number(e["EndLatestSessionTimeSeconds"])
        and abs(e["EndEarliestSessionTimeSeconds"] - lo) <= EPS
        and abs(e["EndLatestSessionTimeSeconds"] - hi) <= EPS
    ]
    if len(finals) > 1:
        return {**_empty("RecoveryTime", "ambiguous_final_recovery"), **extra}
    if not finals:
        ambiguous = any(_candidate(e, complex_id) for e in recoveries)
        status = "ambiguous_assignment" if ambiguous else "no_final_recovery"
        return {**_empty("RecoveryTime", status), **extra}
    final = finals[0]
    source = throttle.get(("throttle_recovery", final["EventNumber"]), {})
    extra = {
        "RecoveryEventId": final["EventId"],
        "RecoveryFullThrottleStatus": source.get("FullThrottleStatus"),
    }
    if not final["EventEligible"]:
        return {**_empty("RecoveryTime", "ineligible_event"), **extra}
    low = source.get("TimeToFullThrottleMinSeconds")
    high = source.get("TimeToFullThrottleMaxSeconds")
    if not (finite_number(low) and finite_number(high)):
        return {**_empty("RecoveryTime", "not_delimited"), **extra}
    return {**_bracket("RecoveryTime", low, high), **extra}


def operational_duration(passage):
    """Duração da janela operacional da 5.3B; contexto, não feature de estilo."""
    status = _window_status(passage)
    if status is None:
        bounds = [
            passage["OperationalStartEarliestSessionTimeSeconds"],
            passage["OperationalStartLatestSessionTimeSeconds"],
            passage["FullThrottleReturnEarliestSessionTimeSeconds"],
            passage["FullThrottleReturnLatestSessionTimeSeconds"],
        ]
        if passage["LeftCensored"] or passage["RightCensored"]:
            status = "censored"
        elif not all(finite_number(b) for b in bounds):
            status = "not_delimited"
        else:
            s_lo, s_hi, r_lo, r_hi = bounds
            return _bracket("OperationalDuration", r_lo - s_hi, r_hi - s_lo)
    return _empty("OperationalDuration", status)


def lap_features(
    *, team, passages, events, minima, durations, throttle, anchors, markers, samples, params
):
    """Uma linha de features por passagem da volta e a auditoria dos anchors."""
    rows, deltas = [], []
    for passage in sorted(passages, key=lambda p: p["RecordOrder"]):
        complex_id = passage["ComplexId"]
        infos = [
            (index, _anchor(anchors.get(markers.get(index), [])))
            for index in passage["MarkerIndices"]
        ]
        speed, lap_deltas = anchor_speed(passage, infos, samples, params)
        deltas.extend(lap_deltas)
        observed, observed_status, context = brake_observed(passage, complex_id, events)
        before, after = _contiguous(passage, complex_id, events)
        limits = []
        shared = passage["SharedEpisodeWith"] and passage["InterventionStatus"] == "observed"
        if shared and UNRESOLVED not in passage["QualityLimitations"]:
            limits.append("includes_ceded_episode")
        if before:
            limits.append("intervention_before_operational_start")
        if after:
            limits.append("intervention_after_operational_exit")
        if context["suspects"]:
            limits.append("suspect_braking_ignored")
        if context["local_fallback"]:
            limits.append("brake_search_local_window_side")
        rows.append(
            {
                **{
                    key: passage[key]
                    for key in (
                        "Season",
                        "Round",
                        "Session",
                        "Driver",
                        "DriverNumber",
                        "LapNumber",
                        "QualifyingSegment",
                    )
                },
                "Team": team,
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
                **associated_minimum(complex_id, minima),
                **speed,
                "BrakeObserved": observed,
                "BrakeObservedStatus": observed_status,
                **brake_duration(observed, complex_id, events, context, durations),
                "BrakingEventIds": _ids(context["reliable"]),
                "SuspectBrakingEventIds": _ids(context["suspects"]),
                **lift_min_throttle(observed, passage, complex_id, events, throttle),
                **start_offset(passage, infos[0][1] if infos else {"usable": False}, before),
                **recovery_time(passage, complex_id, events, throttle),
                **operational_duration(passage),
                "FeatureLimitations": limits,
            }
        )
    return rows, deltas
