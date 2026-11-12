"""Janelas por volta da 5.3B (somente em memória; não lê nem grava artefatos).

- Referência: pontos médios temporais entre os anchors externos de registros vizinhos.
  É um limite computacional de atribuição, independente do estilo, não a entrada/saída
  física da curva. O primeiro e o último registro são limitados pela própria volta.
- Local: primeiro/último anchor do registro ± anchor_context_seconds, dentro da referência.
- Operacional: união dos episódios 5.3A associados aos marcadores do registro na volta.
  Episódios e associações não são recalculados; nenhum evento é reassociado por sobreposição.
"""

from collections import defaultdict

from f1_analysis.processing.corner_complexes.full_throttle import (
    _runs,
    interval_quality,
    prepare_car,
    sustained_full_throttle_duration,
)
from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.car_quality import finite_number
from f1_analysis.processing.telemetry.temporal_validation import CLOCK_EPSILON_SECONDS as EPS

# Mesmo critério da 5.3A (intervention_matching.associate_markers): o anchor é preservado,
# mas seu instante não é usado para limitar janelas.
ANCHOR_BLOCKERS = frozenset(
    {
        "anchor_data_gap",
        "distant_observed_anchor",
        "shared_position_sample",
        "candidate_pool_limited",
        "no_ordered_assignment",
    }
)
UNRESOLVED = frozenset({"insufficient_data", "ambiguous"})


def _anchor(rows):
    if len(rows) != 1:
        flag = "missing_anchor" if not rows else "duplicate_anchor"
        return {"time": None, "raw": None, "status": None, "limits": [flag], "usable": False}
    row = rows[0]
    time = row.get("PositionSessionTimeSeconds")
    limits = sorted(row.get("MappingLimitations") or [])
    usable = (
        finite_number(time)
        and row.get("MappingStatus") not in (None, "unmapped")
        and not ANCHOR_BLOCKERS.intersection(limits)
    )
    return {
        "time": float(time) if finite_number(time) else None,
        "raw": row.get("PositionRawRowIndex"),
        "status": row.get("MappingStatus"),
        "limits": limits,
        "usable": bool(usable),
    }


def _midpoint(left, right):
    """Ponto médio entre anchors utilizáveis em ordem temporal; senão, limite ausente."""
    if not (left["usable"] and right["usable"]) or left["time"] > right["time"] + EPS:
        return None
    return (left["time"] + right["time"]) / 2


def _undefined(flag):
    return {
        "CoverageStatus": "insufficient_data",
        "Limitations": [flag],
        "SampleCount": 0,
        "InvalidSampleCount": 0,
        "MaxGapSeconds": None,
    }


def _inside(time, lo, hi, closed):
    """Intervalo semiaberto [lo, hi); o último registro inclui o fim da volta."""
    if lo is None or hi is None or not finite_number(time):
        return False
    return lo - EPS <= time and (time <= hi + EPS if closed else time < hi - EPS)


def _previous_time(context, position, max_gap):
    """Instante da amostra car anterior (bracket), se válida e contígua; senão None."""
    samples = context["samples"]
    if position is None or position == 0:
        return None
    previous, current = samples[position - 1], samples[position]
    if not previous["valid"] or not finite_number(previous["time"]):
        return None
    if not finite_number(current["time"]) or current["time"] - previous["time"] > max_gap + EPS:
        return None
    return previous["time"]


def _post_return(context, episodes, return_time, lap_end, params):
    """Pleno após o retorno: a confirmação não substitui o instante do retorno."""
    later = [
        e["StartSessionTimeSeconds"]
        for e in episodes
        if e["StartSessionTimeSeconds"] > return_time + EPS
    ]
    limit, kind = (min(later), "next_episode") if later else (lap_end, "lap_end")
    samples = [
        s
        for s in context["samples"]
        if finite_number(s["time"])
        and s["time"] >= return_time - EPS
        and (s["time"] < limit - EPS if later else s["time"] <= limit + EPS)
    ]
    runs = _runs(samples, params)
    first = runs[0] if runs and runs[0]["StartSessionTimeSeconds"] <= return_time + EPS else None
    times = {s["raw_index"]: s["time"] for s in samples}
    confirmed = None
    for run in runs:
        if (
            run["SampleCount"] < params.min_full_throttle_samples
            or run["MaxGapSeconds"] > params.max_gap_seconds + EPS
            or run["DurationSeconds"] < params.min_full_throttle_duration_seconds
        ):
            continue
        for count, raw in enumerate(run["RawRowIndices"], 1):
            elapsed = times[raw] - run["StartSessionTimeSeconds"]
            if (
                count >= params.min_full_throttle_samples
                and elapsed >= params.min_full_throttle_duration_seconds
            ):
                confirmed = times[raw]
                break
        break
    limits = []
    if confirmed is None:
        quality = interval_quality(context, return_time, limit, params)
        limits.append(
            "sustained_return_not_verifiable"
            if quality["CoverageStatus"] != "covered"
            else f"no_sustained_return_before_{kind}"
        )
    return (first["DurationSeconds"] if first else 0.0), confirmed, limits


def _ownership(order, associations):
    """Posse dos episódios compartilhados entre registros da mesma volta.

    Passagens cedem o episódio aos grupos com intervenção que o compartilham. Com um único
    grupo, a posse é dele; com dois ou mais grupos (ou só passagens), o episódio fica com
    todos esses registros, marcado como não resolvido: a 5.4 decide.
    """
    owners = defaultdict(set)
    for record in order:
        for index in record["MarkerIndices"]:
            association = associations.get(index)
            if association and association["AssociationStatus"] == "associated":
                owners[association["EpisodeId"]].add(record["ComplexId"])
    passages = {r["ComplexId"] for r in order if r["RowType"] == "passage"}
    lost, shared, unresolved, events = defaultdict(set), defaultdict(set), set(), []
    for episode, ids in sorted(owners.items()):
        if len(ids) < 2:
            continue
        groups = ids - passages
        keepers = groups or ids
        for complex_id in ids - keepers:
            lost[complex_id].add(episode)
        for complex_id in ids:
            shared[complex_id].update(ids - {complex_id})
        if len(keepers) > 1:
            unresolved.update(keepers)
        resolution = "unresolved" if len(keepers) > 1 else "owned_by_group"
        events.append(
            {
                "EpisodeId": episode,
                "Owners": sorted(ids),
                "Keepers": sorted(keepers),
                "Resolution": resolution,
            }
        )
    return lost, shared, unresolved, events


def _lap_offset(context):
    """SessionTime - Time é constante numa volta; permite converter limites para tempo de volta."""
    offsets = [
        s["time"] - s["lap_time"]
        for s in context["samples"]
        if finite_number(s["time"]) and finite_number(s["lap_time"])
    ]
    if not offsets or max(offsets) - min(offsets) > 1e-3:
        return None
    return sorted(offsets)[len(offsets) // 2]


def build_passages(
    *,
    laps,
    records,
    markers,
    audits,
    anchors,
    minima,
    telemetry,
    car_quality,
    complex_parameters,
    parameters,
    identity,
):
    """Uma linha por volta × registro estrutural da 5.3A, inclusive passagens e provisórios."""
    params = complex_parameters
    order = sorted(records, key=lambda r: r["FirstMarkerIndex"])
    marker_keys = {m["MarkerIndex"]: (m["MarkerNumber"], m["MarkerLetter"] or "") for m in markers}
    anchors_by_lap = defaultdict(lambda: defaultdict(list))
    for row in anchors:
        corner = row["CornerNumber"], row["CornerLetter"] or ""
        anchors_by_lap[(row["Driver"], row["LapNumber"])][corner].append(row)
    minima_by_lap = defaultdict(list)
    for row in minima:
        minima_by_lap[(row["Driver"], row["LapNumber"])].append(row)
    audit_by_lap = {(a["Driver"], a["LapNumber"]): a for a in audits}
    rows, lap_audits = [], []
    for lap in laps:
        key = lap["Driver"], lap["LapNumber"]
        lap_identity = {field: lap[field] for field in IDENTITY_FIELDS}
        audit = audit_by_lap.get(key)
        issues = set(audit["limitations"]) if audit else {"missing_corner_complexes_audit"}
        blocking = set() if audit else {"missing_corner_complexes_audit"}
        data = telemetry.get(key)
        if data is None or data.empty:
            issues.add("missing_telemetry")
        context = prepare_car(data, car_quality.get(key, {}), params)
        issues.update(context["limitations"])
        times = [s["time"] for s in context["samples"] if finite_number(s["time"])]
        lap_start, lap_end = (min(times), max(times)) if times else (None, None)
        offset = _lap_offset(context)
        if offset is None:
            issues.add("lap_time_offset_unavailable")
        position = {s["raw_index"]: i for i, s in enumerate(context["samples"])}
        pos_times = []
        if data is not None and not data.empty:
            pos = data.loc[data.DataStream.eq("pos")]
            pos_times = sorted(float(t.total_seconds()) for t in pos.SessionTime.dropna())
        associations = {a["MarkerIndex"]: a for a in (audit or {}).get("marker_associations", [])}
        episodes = sorted(
            (audit or {}).get("episodes", []), key=lambda e: e["StartSessionTimeSeconds"]
        )
        by_id = {e["EpisodeId"]: e for e in episodes}
        unassigned = set((audit or {}).get("unassigned_episode_ids", []))
        anchor_info = {}
        for index, corner in marker_keys.items():
            info = _anchor(anchors_by_lap[key].get(corner, []))
            association = associations.get(index, {})
            expected = association.get("AnchorSessionTimeSeconds")
            if (
                finite_number(expected)
                and info["time"] is not None
                and abs(expected - info["time"]) > EPS
            ):
                blocking.add("anchor_source_mismatch")
            anchor_info[index] = info
        issues.update(blocking)
        lost, shared, unresolved, shared_events = _ownership(order, associations)
        for k, record in enumerate(order):
            complex_id, indices = record["ComplexId"], record["MarkerIndices"]
            infos = [anchor_info[i] for i in indices]
            first, last = infos[0], infos[-1]
            limits = set(issues)
            closed = k == len(order) - 1
            if k == 0:
                lo, lo_method = lap_start, "lap_start"
                limits.add("reference_bounded_by_lap_start")
            else:
                lo = _midpoint(anchor_info[order[k - 1]["MarkerIndices"][-1]], first)
                lo_method = "anchor_midpoint"
            if closed:
                hi, hi_method = lap_end, "lap_end"
                limits.add("reference_bounded_by_lap_end")
            else:
                hi = _midpoint(last, anchor_info[order[k + 1]["MarkerIndices"][0]])
                hi_method = "anchor_midpoint"
            if lo is None:
                lo_method = "unavailable"
                limits.add("reference_start_unavailable")
            if hi is None:
                hi_method = "unavailable"
                limits.add("reference_end_unavailable")
            if lo is not None and hi is not None and lo >= hi - EPS:
                limits.add("inverted_reference_window")
                lo = hi = None
                lo_method = hi_method = "unavailable"
            # Janela local: primeiro/último anchor ± contexto, limitada à referência e à volta.
            context_seconds = parameters.anchor_context_seconds
            local_lo = first["time"] - context_seconds if first["usable"] else None
            local_hi = last["time"] + context_seconds if last["usable"] else None
            floor = lo if lo is not None else lap_start
            ceiling = hi if hi is not None else lap_end
            if local_lo is not None and floor is not None:
                local_lo = max(local_lo, floor)
            if local_hi is not None and ceiling is not None:
                local_hi = min(local_hi, ceiling)
            if local_lo is not None and local_hi is not None and local_lo >= local_hi - EPS:
                local_lo = local_hi = None
            reference_quality = (
                interval_quality(context, lo, hi, params)
                if lo is not None and hi is not None
                else _undefined("reference_window_undefined")
            )
            local_quality = (
                interval_quality(context, local_lo, local_hi, params)
                if local_lo is not None and local_hi is not None
                else _undefined("local_window_undefined")
            )
            # Intervenção é observação por volta; RowType/IdentificationStatus não mudam.
            statuses = [
                associations.get(i, {}).get("AssociationStatus", "insufficient_data")
                for i in indices
            ]
            own_ids = {
                associations[i]["EpisodeId"]
                for i, status in zip(indices, statuses, strict=True)
                if status == "associated"
            } - lost[complex_id]
            own = sorted((by_id[e] for e in own_ids), key=lambda e: e["StartSessionTimeSeconds"])
            if own:
                intervention = "observed"
            elif lost[complex_id]:
                intervention = "shared_with_neighbor"
                limits.add("episode_owned_by_neighbor")
            elif statuses and all(s == "no_detected_intervention" for s in statuses):
                intervention = "not_detected"
            else:
                intervention = "insufficient_data"
            if intervention == "not_detected" and local_quality["CoverageStatus"] != "covered":
                # Sem cobertura local, a ausência observada não é afirmada.
                intervention = "insufficient_data"
                limits.add("absence_not_verifiable_in_local_window")
            if complex_id in unresolved:
                limits.add("shared_episode_unresolved")
            for index, status in zip(indices, statuses, strict=True):
                if status in UNRESOLVED:
                    limits.update(associations.get(index, {}).get("Limitations", []))
            associated = [n for n, s in enumerate(statuses) if s == "associated"]
            left_censored = right_censored = inner_unresolved = False
            operational = {
                "OperationalStartEarliestSessionTimeSeconds": None,
                "OperationalStartLatestSessionTimeSeconds": None,
                "OperationalStartCarRawRowIndex": None,
                "OperationalStartKind": None,
                "FullThrottleReturnEarliestSessionTimeSeconds": None,
                "FullThrottleReturnLatestSessionTimeSeconds": None,
                "FullThrottleReturnCarRawRowIndex": None,
                "PostReturnFullThrottleSeconds": None,
                "SustainedFullThrottleConfirmed": None,
                "SustainedFullThrottleConfirmedSessionTimeSeconds": None,
                "MaxInternalFullThrottleSeconds": None,
                "CrossesReferenceStart": None,
                "CrossesReferenceEnd": None,
            }
            if own:
                left_censored = any(s in UNRESOLVED for s in statuses[: associated[0]])
                right_censored = any(s in UNRESOLVED for s in statuses[associated[-1] + 1 :])
                inner_unresolved = any(
                    s in UNRESOLVED for s in statuses[associated[0] : associated[-1] + 1]
                )
                start_episode, last_episode = own[0], own[-1]
                start_raw = start_episode["StartCarRawRowIndex"]
                start_position = position.get(start_raw)
                if start_position is None:
                    # Episódio 5.3A sem a amostra car correspondente: fonte inconsistente.
                    blocking.add("episode_sample_mismatch")
                    start_sample = {"brake": None}
                else:
                    start_sample = context["samples"][start_position]
                start_earliest = _previous_time(context, start_position, params.max_gap_seconds)
                if start_earliest is None:
                    left_censored = True
                    limits.add("operational_start_not_bracketed")
                operational.update(
                    OperationalStartEarliestSessionTimeSeconds=start_earliest,
                    OperationalStartLatestSessionTimeSeconds=start_episode[
                        "StartSessionTimeSeconds"
                    ],
                    OperationalStartCarRawRowIndex=start_raw,
                    OperationalStartKind="brake"
                    if start_sample["brake"] is True
                    else "throttle_below_full",
                    CrossesReferenceStart=lo is not None
                    and start_episode["StartSessionTimeSeconds"] < lo - EPS,
                )
                if last_episode["RecoveryObserved"]:
                    return_time = last_episode["EndSessionTimeSeconds"]
                    return_raw = last_episode["EndCarRawRowIndex"]
                    post, confirmed, notes = _post_return(
                        context, episodes, return_time, lap_end, params
                    )
                    limits.update(notes)
                    operational.update(
                        FullThrottleReturnEarliestSessionTimeSeconds=_previous_time(
                            context, position.get(return_raw), params.max_gap_seconds
                        ),
                        FullThrottleReturnLatestSessionTimeSeconds=return_time,
                        FullThrottleReturnCarRawRowIndex=return_raw,
                        PostReturnFullThrottleSeconds=post,
                        SustainedFullThrottleConfirmed=confirmed is not None,
                        SustainedFullThrottleConfirmedSessionTimeSeconds=confirmed,
                        CrossesReferenceEnd=hi is not None and return_time > hi + EPS,
                    )
                else:
                    right_censored = True
                    limits.add("full_throttle_return_not_observed")
                if len(own) > 1:
                    internal = max(
                        sustained_full_throttle_duration(
                            context,
                            a["EndSessionTimeSeconds"],
                            b["StartSessionTimeSeconds"],
                            params,
                        )
                        for a, b in zip(own, own[1:], strict=False)
                    )
                    operational["MaxInternalFullThrottleSeconds"] = internal
                    if internal >= params.min_full_throttle_duration_seconds:
                        limits.add("internal_sustained_full_throttle")
                if left_censored:
                    limits.add("operational_left_censored")
                if right_censored:
                    limits.add("operational_right_censored")
                if inner_unresolved:
                    limits.add("inner_marker_unresolved")
            insufficient, caveats = sorted(blocking), []
            local_defects = []
            if not (first["usable"] and last["usable"]):
                local_defects.append("anchor_unusable")
            if local_quality["CoverageStatus"] != "covered":
                local_defects.append("local_window_not_covered")
            if intervention == "insufficient_data":
                insufficient.append("intervention_not_determined")
            elif intervention == "observed":
                # Episódios elegíveis são cobertos e os anchors associados passaram pelo
                # entorno da 5.3A; defeitos fora da janela operacional tornam a passagem parcial.
                caveats.extend(local_defects)
            else:
                # Sem janela operacional própria, a observação principal é a janela local.
                insufficient.extend(local_defects)
            if insufficient:
                quality = "insufficient_data"
            elif reference_quality["CoverageStatus"] == "covered" and not (
                caveats or left_censored or right_censored or inner_unresolved
            ):
                quality = "complete"
            else:
                quality = "partial"
            limits.update(insufficient + caveats)
            limits.update(reference_quality["Limitations"])
            limits.update(local_quality["Limitations"])
            candidate_episodes = (
                sorted(
                    e["EpisodeId"]
                    for e in episodes
                    if e["EpisodeId"] in unassigned
                    and e["StartSessionTimeSeconds"] <= hi + EPS
                    and e["EndSessionTimeSeconds"] >= lo - EPS
                )
                if lo is not None and hi is not None
                else []
            )
            rows.append(
                {
                    **identity,
                    **{f: lap_identity[f] for f in IDENTITY_FIELDS if f not in identity},
                    "RecordOrder": k + 1,
                    "ComplexId": complex_id,
                    "RowType": record["RowType"],
                    "IdentificationStatus": record["IdentificationStatus"],
                    "MarkerIndices": list(indices),
                    "MarkerLabels": list(record["MarkerLabels"]),
                    "StructuralLimitations": list(record["Limitations"]),
                    "LapStartSessionTimeSeconds": offset,
                    "AnchorSessionTimesSeconds": [a["time"] for a in infos],
                    "AnchorRawRowIndices": [a["raw"] for a in infos],
                    "AnchorMappingStatuses": [a["status"] for a in infos],
                    "AnchorLimitations": sorted({flag for a in infos for flag in a["limits"]}),
                    "ReferenceStartSessionTimeSeconds": lo,
                    "ReferenceEndSessionTimeSeconds": hi,
                    "ReferenceStartMethod": lo_method,
                    "ReferenceEndMethod": hi_method,
                    "LocalStartSessionTimeSeconds": local_lo,
                    "LocalEndSessionTimeSeconds": local_hi,
                    "InterventionStatus": intervention,
                    "NoDetectedIntervention": {
                        "observed": False,
                        "shared_with_neighbor": False,
                        "not_detected": True,
                    }.get(intervention),
                    "OperationalEpisodeIds": [e["EpisodeId"] for e in own],
                    "OperationalEventIds": sorted({x for e in own for x in e["EventIds"]}),
                    **operational,
                    "LeftCensored": left_censored if own else None,
                    "RightCensored": right_censored if own else None,
                    "SharedEpisodeWith": sorted(shared[complex_id]),
                    "CandidateEpisodeIds": candidate_episodes,
                    "CandidateMinimumNumbers": sorted(
                        m["MinimumNumber"]
                        for m in minima_by_lap[key]
                        if _inside(m.get("PlateauStartSessionTimeSeconds"), lo, hi, closed)
                    ),
                    "ReferenceCoverageStatus": reference_quality["CoverageStatus"],
                    "LocalCoverageStatus": local_quality["CoverageStatus"],
                    "ReferenceCarSampleCount": reference_quality["SampleCount"],
                    "ReferenceInvalidCarSampleCount": reference_quality["InvalidSampleCount"],
                    "ReferenceMaxCarGapSeconds": reference_quality["MaxGapSeconds"],
                    "ReferencePosSampleCount": sum(_inside(t, lo, hi, closed) for t in pos_times),
                    "PassageQualityStatus": quality,
                    "QualityLimitations": sorted(limits),
                }
            )
        lap_audits.append(
            {
                **lap_identity,
                "limitations": sorted(issues),
                "shared_episodes": shared_events,
                "lap_start_session_seconds": lap_start,
                "lap_end_session_seconds": lap_end,
            }
        )
    return rows, lap_audits
