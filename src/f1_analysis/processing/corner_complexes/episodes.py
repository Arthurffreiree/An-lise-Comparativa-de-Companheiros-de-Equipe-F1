"""Episódios a partir dos eventos 4.x existentes, sem redetectar movimentos."""

from f1_analysis.processing.telemetry.car_quality import METRIC_EXCLUSION_TOKENS, finite_number
from f1_analysis.processing.telemetry.temporal_validation import (
    CLOCK_EPSILON_SECONDS as EPS,
)

from .full_throttle import interval_quality


def _record(event, kind, positions, samples):
    observed = "ObservedBrakeCarRawRowIndex" if kind == "braking" else "ObservedCarRawRowIndex"
    first, last = event.get(f"First{observed}"), event.get(f"Last{observed}")
    flags = list(filter(None, (event.get("EventLimitations") or "").split(";")))
    record = {
        "EventId": f"{kind}:{event['EventNumber']}",
        "EventType": kind,
        "EventStatus": event.get("EventStatus"),
        "Limitations": flags,
        "Excluded": any(token in flags for token in METRIC_EXCLUSION_TOKENS),
        "StartSessionTimeSeconds": None,
        "EndSessionTimeSeconds": None,
        "_first": positions.get(first),
        "_last": positions.get(last),
    }
    if event.get("TimeReference") != "SessionTime":
        record["Limitations"].append("unsupported_event_clock")
    elif record["_first"] is None or record["_last"] is None:
        record["Limitations"].append("missing_event_observed_indices")
    elif record["_last"] < record["_first"]:
        record["Limitations"].append("inverted_event_indices")
    else:
        lo, hi = samples[record["_first"]]["time"], samples[record["_last"]]["time"]
        if finite_number(lo) and finite_number(hi):
            record.update(StartSessionTimeSeconds=lo, EndSessionTimeSeconds=hi)
    return record


def _intervention_start(record, samples, params):
    """Primeira amostra da intervenção efetiva para a regra de separação.

    A 4.2 inicia a redução logo após o máximo, ainda que esse trecho continue em
    pleno (ex.: 100 → 99% durante uma reta). Para a 5.3A, a redução começa na
    primeira amostra que deixa de ser pleno válido: abaixo do limiar ou inválida
    (censura). Uma frenagem começa no primeiro Brake=True observado, mesmo com
    acelerador ainda pleno, pois é a transição física do pedal.
    """
    first, last = record["_first"], record["_last"]
    if record["EventType"] != "throttle_reduction":
        return first
    return next(
        (
            i
            for i in range(first, last + 1)
            if not (
                samples[i]["valid"] and samples[i]["throttle"] >= params.full_throttle_threshold
            )
        ),
        first,
    )


def _expand(record, context, params):
    samples = context["samples"]
    first, last = record["_first"], record["_last"]
    flags = []
    # O mínimo observado da redução deve ocorrer antes da recuperação. Para um
    # freio, o primeiro pedal parcial já permite procurar a recuperação posterior.
    partial = [
        i
        for i in range(first, last + 1)
        if samples[i]["valid"] and samples[i]["throttle"] < params.full_throttle_threshold
    ]
    target = (
        last if record["EventType"] == "throttle_reduction" else partial[0] if partial else first
    )
    if not partial:
        flags.append("no_valid_partial_throttle_in_intervention")
    start = _intervention_start(record, samples, params)
    finish, recovered = first, False
    for i in range(first, len(samples)):
        sample = samples[i]
        if not sample["valid"]:
            flags.extend(sample["limitations"])
            break
        if i > first and sample["time"] - samples[i - 1]["time"] > params.max_gap_seconds + EPS:
            flags.append("car_data_gap")
            break
        finish = i
        if i > target and sample["throttle"] >= params.full_throttle_threshold:
            recovered = True
            break
    if not recovered:
        flags.append("recovery_not_observed")
    if finish < start:
        # Defeito antes da primeira amostra parcial: o início observado do evento é
        # preservado, e o episódio continua censurado (inelegível).
        start = first
    lo, hi = samples[start]["time"], samples[finish]["time"]
    quality = interval_quality(context, lo, hi, params)
    flags.extend(quality["Limitations"])
    if record["EventStatus"] != "complete":
        flags.append("incomplete_intervention_event")
    if record["Excluded"]:
        flags.append("excluded_intervention_event")
    return {
        "StartSessionTimeSeconds": lo,
        "EndSessionTimeSeconds": hi,
        "EventStartSessionTimeSeconds": samples[first]["time"],
        "StartCarRawRowIndex": samples[start]["raw_index"],
        "EndCarRawRowIndex": samples[finish]["raw_index"],
        "RecoverySessionTimeSeconds": hi if recovered else None,
        "RecoveryCarRawRowIndex": samples[finish]["raw_index"] if recovered else None,
        "RecoveryObserved": recovered,
        "HasBraking": record["EventType"] == "braking",
        "HasThrottleReduction": record["EventType"] == "throttle_reduction",
        "InterventionEventIds": [record["EventId"]],
        "EventIds": [record["EventId"]],
        "ExcludedEventIds": [record["EventId"]] if record["Excluded"] else [],
        "IncompleteEventIds": [record["EventId"]] if record["EventStatus"] != "complete" else [],
        "CompleteInterventionEventIds": [record["EventId"]]
        if record["EventStatus"] == "complete" and not record["Excluded"]
        else [],
        "Limitations": sorted(set(flags + record["Limitations"])),
        "Eligible": bool(
            recovered
            and partial
            and quality["CoverageStatus"] == "covered"
            and not record["Excluded"]
            and record["EventStatus"] == "complete"
        ),
    }


def build_episodes(context, braking, throttle, params):
    """Retorne episódios e auditoria incluindo eventos excluídos/sem recuperação.

    Identidades de freios a pleno são conservadas, mas nunca iniciam episódio.
    Eventos auxiliares são ligados por sobreposição observada; não estendem os
    episódios através de uma recuperação ou de defeitos na cobertura.
    """
    samples = context["samples"]
    positions = {sample["raw_index"]: i for i, sample in enumerate(samples)}
    records = [_record(event, "braking", positions, samples) for event in braking]
    records += [_record(event, event["EventType"], positions, samples) for event in throttle]
    audit = {
        "event_records": [],
        "full_throttle_braking_events": [],
        "unusable_event_ids": [],
        "reduction_intervals": [],
        "unassigned_event_ids": [],
    }
    seeds = []
    for record in records:
        lo, hi = record["StartSessionTimeSeconds"], record["EndSessionTimeSeconds"]
        if lo is None or hi is None or not context["clock_valid"]:
            audit["unusable_event_ids"].append(record["EventId"])
            continue
        if record["EventType"] == "throttle_reduction":
            audit["reduction_intervals"].append([lo, hi])
        if record["EventType"] not in ("braking", "throttle_reduction"):
            continue
        if record["EventType"] == "braking":
            body = samples[record["_first"] : record["_last"] + 1]
            brake_body = [sample for sample in body if sample["brake"] is True]
            only_full = brake_body and all(
                sample["valid"] and sample["throttle"] >= params.full_throttle_threshold
                for sample in brake_body
            )
            if only_full:
                audit["full_throttle_braking_events"].append(
                    {
                        "EventId": record["EventId"],
                        "StartSessionTimeSeconds": lo,
                        "EndSessionTimeSeconds": hi,
                        "SampleCount": len(brake_body),
                        "RawRowIndices": [sample["raw_index"] for sample in brake_body],
                        "Limitations": ["braking_only_at_full_throttle", *record["Limitations"]],
                    }
                )
                continue
        seeds.append(_expand(record, context, params))
    seeds.sort(key=lambda s: (s["StartSessionTimeSeconds"], s["InterventionEventIds"][0]))
    episodes = []
    for seed in seeds:
        if not episodes:
            episodes.append(seed)
            continue
        current = episodes[-1]
        separate = seed["StartSessionTimeSeconds"] >= current["EndSessionTimeSeconds"] - EPS
        between = interval_quality(
            context, current["EndSessionTimeSeconds"], seed["StartSessionTimeSeconds"], params
        )
        if separate:
            full_between = any(
                sample["valid"]
                and sample["throttle"] >= params.full_throttle_threshold
                and current["EndSessionTimeSeconds"] - EPS
                <= sample["time"]
                <= seed["StartSessionTimeSeconds"] + EPS
                for sample in samples
            )
            if full_between:
                episodes.append(seed)
                continue
            # Sem retorno observado, a recuperação de um fragmento posterior não
            # demonstra um episódio independente. Encadeie os IDs, mas a cobertura
            # defeituosa torna o grupo censurado; não reconstrua continuidade física.
            if between["CoverageStatus"] != "covered":
                current["Limitations"].append("unobserved_separation_across_invalid_data")
                current["Limitations"].extend(between["Limitations"])
        if seed["EndSessionTimeSeconds"] > current["EndSessionTimeSeconds"] + EPS:
            for field in (
                "EndSessionTimeSeconds",
                "EndCarRawRowIndex",
                "RecoverySessionTimeSeconds",
                "RecoveryCarRawRowIndex",
                "RecoveryObserved",
            ):
                current[field] = seed[field]
        for field in (
            "InterventionEventIds",
            "EventIds",
            "ExcludedEventIds",
            "IncompleteEventIds",
            "CompleteInterventionEventIds",
            "Limitations",
        ):
            current[field] = sorted(set(current[field] + seed[field]))
        current["EventStartSessionTimeSeconds"] = min(
            current["EventStartSessionTimeSeconds"], seed["EventStartSessionTimeSeconds"]
        )
        current["HasBraking"] |= seed["HasBraking"]
        current["HasThrottleReduction"] |= seed["HasThrottleReduction"]
        quality = interval_quality(
            context, current["StartSessionTimeSeconds"], current["EndSessionTimeSeconds"], params
        )
        current["Eligible"] = bool(
            current["RecoveryObserved"]
            and current["CompleteInterventionEventIds"]
            and not current["ExcludedEventIds"]
            and quality["CoverageStatus"] == "covered"
        )
    for number, episode in enumerate(episodes, 1):
        episode["EpisodeId"] = number
        lo, hi = episode["StartSessionTimeSeconds"], episode["EndSessionTimeSeconds"]
        # Pleno inicial dos eventos 4.x que ficou fora do episódio (auditoria).
        episode["LeadingFullThrottleTrimSeconds"] = max(
            0.0, lo - episode["EventStartSessionTimeSeconds"]
        )
        related = [
            record
            for record in records
            if record["StartSessionTimeSeconds"] is not None
            and record["EndSessionTimeSeconds"] >= lo - EPS
            and record["StartSessionTimeSeconds"] <= hi + EPS
        ]
        episode["EventIds"] = sorted(set(episode["EventIds"] + [r["EventId"] for r in related]))
        episode["AuxiliaryEventIds"] = [
            r["EventId"] for r in related if r["EventId"] not in episode["InterventionEventIds"]
        ]
        if any(r["EventId"] in episode["EventIds"] for r in audit["full_throttle_braking_events"]):
            episode["Limitations"] = sorted(
                set(episode["Limitations"] + ["braking_only_at_full_throttle"])
            )
    assigned = {event_id for episode in episodes for event_id in episode["EventIds"]}
    audit["unassigned_event_ids"] = [r["EventId"] for r in records if r["EventId"] not in assigned]
    audit["event_records"] = [
        {k: v for k, v in r.items() if not k.startswith("_")} for r in records
    ]
    audit["episode_count"] = len(episodes)
    audit["eligible_episode_count"] = sum(e["Eligible"] for e in episodes)
    return episodes, audit
