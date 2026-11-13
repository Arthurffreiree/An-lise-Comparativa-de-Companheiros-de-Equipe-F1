"""Integração offline da Etapa 6: fontes conferidas pela cadeia de recibos, produto e recibo."""

import inspect
import json
import logging
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from f1_analysis.config.settings import Settings
from f1_analysis.processing.complex_associations import parameters as associations
from f1_analysis.processing.complex_associations.pipeline import _implementation_current
from f1_analysis.processing.complex_associations.schema import SCHEMAS as ASSOCIATION_SCHEMAS
from f1_analysis.processing.complex_regions import windows
from f1_analysis.processing.complex_regions.pipeline import (
    ANCHOR_COLUMNS,
    _raw_hashes,
    _read,
    _sha,
)
from f1_analysis.processing.complex_regions.schema import PASSAGE_SCHEMA
from f1_analysis.processing.corner_complexes import analysis as complexes
from f1_analysis.processing.corner_complexes.full_throttle import prepare_car
from f1_analysis.processing.corner_complexes.parameters import ComplexParameters
from f1_analysis.processing.corner_mapping import marker_matching
from f1_analysis.processing.driving_features.extraction import (
    KNOWN_BRAKE_STATUSES,
    SUSPECT,
    lap_features,
    speed_samples,
)
from f1_analysis.processing.driving_features.parameters import (
    ALGORITHM_VERSION,
    SCHEMA_VERSION,
    FeatureParameters,
)
from f1_analysis.processing.driving_features.schema import (
    AVAILABLE,
    FEATURE_SCHEMA,
    FEATURES,
    OUTPUT,
)
from f1_analysis.processing.qualifying_laps import processed_qualifying_path
from f1_analysis.processing.telemetry import pipeline as braking_source
from f1_analysis.processing.telemetry import temporal_validation, throttle_events
from f1_analysis.processing.telemetry.car_quality import assess_car_quality
from f1_analysis.processing.telemetry.temporal_validation import CLOCK_EPSILON_SECONDS as EPS
from f1_analysis.utils.paths import SessionKey
from f1_analysis.utils.push_selection import load_push_selection
from f1_analysis.utils.storage import atomic_target, json_value, read_json, write_json

logger = logging.getLogger(__name__)
MARKER_COLUMNS = ["MarkerIndex", "MarkerNumber", "MarkerLetter"]
BRAKING_COLUMNS = [
    "Driver",
    "LapNumber",
    "EventNumber",
    "BrakeDurationMinSeconds",
    "BrakeDurationMaxSeconds",
]
THROTTLE_COLUMNS = [
    "Driver",
    "LapNumber",
    "EventType",
    "EventNumber",
    "ThrottleMinPercent",
    "TimeToFullThrottleMinSeconds",
    "TimeToFullThrottleMaxSeconds",
    "FullThrottleStatus",
]
BRACKETED = ("BrakeDuration", "InterventionStartOffset", "RecoveryTime", "OperationalDuration")
DURATIONS = ("BrakeDuration", "RecoveryTime", "OperationalDuration")


def _load_source(path, root, expected_sha, schema=None, columns=None):
    """Fonte idêntica à versão referida pelo recibo anterior (mesmo hash); leitura local."""
    provenance, content = _read(path, root)
    try:
        if content is None or expected_sha is None:
            raise ValueError("Fonte ausente ou sem hash de referência no recibo anterior")
        if provenance["sha256"] != expected_sha:
            raise ValueError("Fonte difere da versão consumida pela etapa anterior")
        if schema is None:
            provenance["status"] = "available"
            return provenance, json.loads(content)
        parquet = pq.ParquetFile(BytesIO(content))
        if not parquet.schema_arrow.equals(schema, check_metadata=False):
            raise ValueError("Schema incompatível")
        provenance["status"] = "available"
        return provenance, parquet.read(columns=columns).to_pylist()
    except (ValueError, TypeError, OSError) as exc:
        provenance.update(status="unavailable_or_stale", reason=str(exc))
        return provenance, None


def _load_associations(folder, root, selection_sha, inputs):
    """Recibo e produtos 5.4 atuais: mesma seleção, telemetrias, saídas e implementação."""
    provenance, content = _read(folder / "processing.json", root)
    provenance["outputs"] = {}
    try:
        if content is None:
            raise ValueError("Recibo 5.4 ausente ou ilegível")
        receipt = json.loads(content)
        if receipt.get("status") not in ("success", "partial"):
            raise ValueError("Status 5.4 sem produtos utilizáveis")
        versions = receipt.get("algorithm_version"), receipt.get("schema_version")
        if versions != (associations.ALGORITHM_VERSION, associations.SCHEMA_VERSION):
            raise ValueError("Versões 5.4 incompatíveis")
        if receipt.get("selection_sha256") != selection_sha:
            raise ValueError("Seleção de push laps mudou desde a 5.4")
        if _raw_hashes(receipt.get("telemetry_inputs", [])) != _raw_hashes(inputs):
            raise ValueError("Telemetrias mudaram desde a 5.4")
        _implementation_current(receipt["implementation_sha256"])
        products = {}
        for name, schema in ASSOCIATION_SCHEMAS.items():
            data = (folder / name).read_bytes()
            provenance["outputs"][name] = _sha(data)
            if receipt["output_sha256"].get(name) != provenance["outputs"][name]:
                raise ValueError(f"Saída 5.4 alterada após o recibo: {name}")
            table = pq.ParquetFile(BytesIO(data)).read()
            if not table.schema.equals(schema, check_metadata=False) or (
                table.schema.metadata != schema.metadata
            ):
                raise ValueError(f"Schema 5.4 incompatível: {name}")
            products[name.removesuffix(".parquet")] = table.to_pylist()
        provenance["status"] = "available"
        return provenance, products, receipt
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as exc:
        provenance.update(status="unavailable_or_stale", reason=str(exc))
        return provenance, {}, None


def _teams(selection, expected_sha):
    """Equipe por piloto, lida da mesma seleção processada (hash conferido)."""
    content = selection.read_bytes()
    if _sha(content) != expected_sha:
        raise ValueError("Seleção mudou durante a leitura")
    laps = pd.read_parquet(BytesIO(content), columns=["Driver", "Team"])
    teams = laps.dropna().drop_duplicates()
    if teams.Driver.duplicated().any():
        raise ValueError("Piloto com mais de uma equipe na seleção")
    return dict(zip(teams.Driver, teams.Team, strict=True))


def _by_lap(rows):
    grouped = defaultdict(list)
    for row in rows or []:
        grouped[(row["Driver"], row["LapNumber"])].append(row)
    return grouped


def _check_integrity(rows, passages, products):
    """Regras obrigatórias da etapa; violação indica defeito de implementação."""
    key = ("Driver", "LapNumber", "ComplexId")
    produced = Counter(tuple(r[k] for k in key) for r in rows)
    expected = Counter(tuple(p[k] for k in key) for p in passages)
    if produced != expected or any(n > 1 for n in produced.values()):
        raise RuntimeError("Linhas de features diferentes das passagens da 5.3B")
    events = {(e["Driver"], e["LapNumber"], e["EventId"]): e for e in products["event_assignments"]}
    minima = {
        (m["Driver"], m["LapNumber"], m["MinimumNumber"]): m
        for m in products["minimum_assignments"]
    }
    lists = {
        (p["Driver"], p["LapNumber"], p["ComplexId"]): p for p in products["passage_associations"]
    }
    for row in rows:
        lap, complex_id = (row["Driver"], row["LapNumber"]), row["ComplexId"]
        used = [(i, "braking") for i in row["BrakingEventIds"]]
        used += [(i, "throttle_reduction") for i in row["LiftEventIds"]]
        if row["RecoveryEventId"]:
            used.append((row["RecoveryEventId"], "throttle_recovery"))
        for event_id, kind in used:
            event = events.get((*lap, event_id))
            if (
                event is None
                or event["EventType"] != kind
                or event["AssignmentStatus"] != "assigned"
                or event["AssignedComplexId"] != complex_id
            ):
                raise RuntimeError("Evento usado sem atribuição exclusiva à passagem")
        for event_id in row["BrakingEventIds"]:
            event = events[(*lap, event_id)]
            if not event["EventEligible"] or SUSPECT in event["AssignmentLimitations"]:
                raise RuntimeError("Frenagem inelegível ou suspeita nas métricas")
        if not set(row["BrakingEventIds"]) <= set(lists[(*lap, complex_id)]["BrakingEventIds"]):
            raise RuntimeError("Frenagens fora da lista da 5.4")
        for number in row["AssociatedMinimumNumbers"]:
            minimum = minima.get((*lap, number))
            if (
                minimum is None
                or minimum["AssignmentStatus"] != "assigned"
                or minimum["AssignedComplexId"] != complex_id
                or not minimum["MinimumEligible"]
            ):
                raise RuntimeError("Mínimo usado sem atribuição elegível à passagem")
        for value, status in FEATURES.items():
            if (row[value] is None) != (row[status] != AVAILABLE):
                raise RuntimeError(f"Valor e status incoerentes: {value}")
        if (row["BrakeObserved"] is None) == (row["BrakeObservedStatus"] in KNOWN_BRAKE_STATUSES):
            raise RuntimeError("BrakeObserved e motivo incoerentes")
        if (
            row["BrakeObserved"] is False
            and row["BrakeDurationStatus"] != "not_applicable_no_braking"
        ):
            raise RuntimeError("Duração de frenagem sem frenagem observada")
        if row["BrakeObserved"] is True and row["LiftMinThrottleStatus"] != (
            "not_applicable_braking_present"
        ):
            raise RuntimeError("Alívio calculado em passagem com frenagem")
        for name in BRACKETED:
            value = row[f"{name}Seconds"]
            if value is None:
                continue
            lo, hi = row[f"{name}MinSeconds"], row[f"{name}MaxSeconds"]
            if not (lo - EPS <= value <= hi + EPS):
                raise RuntimeError(f"Bracket incoerente: {name}")
            if name in DURATIONS and lo < -EPS:
                raise RuntimeError(f"Duração negativa: {name}")
        lift = row["LiftMinThrottlePct"]
        if lift is not None and not 0 <= lift <= 100:
            raise RuntimeError("Throttle fora do domínio")


def _session_audit(rows, deltas, params):
    def counts(column):
        return dict(sorted(Counter(str(r[column]) for r in rows).items()))

    accepted = [d for d in deltas if d <= params.max_anchor_speed_delta_seconds + EPS]
    statuses = {status: counts(status) for status in FEATURES.values()}
    coverage = defaultdict(Counter)
    for row in rows:
        cell = coverage[(row["Driver"], row["RecordOrder"], row["ComplexId"])]
        cell["Passages"] += 1
        cell["BrakeKnown"] += row["BrakeObserved"] is not None
        for value in FEATURES:
            cell[value] += row[value] is not None
    suspects = {
        (r["Driver"], r["LapNumber"], event) for r in rows for event in r["SuspectBrakingEventIds"]
    }
    return {
        "passages": len(rows),
        "available_counts": {value: sum(r[value] is not None for r in rows) for value in FEATURES},
        "feature_status_counts": {"BrakeObservedStatus": counts("BrakeObservedStatus"), **statuses},
        "brake_observed_counts": counts("BrakeObserved"),
        "limitation_counts": dict(
            sorted(Counter(f for r in rows for f in r["FeatureLimitations"]).items())
        ),
        "anchor_speed_audit": {
            "usable_anchors_evaluated": len(deltas),
            "accepted": len(accepted),
            "rejected_beyond_tolerance": len(deltas) - len(accepted),
            "median_accepted_delta_seconds": float(np.median(accepted)) if accepted else None,
            "max_accepted_delta_seconds": max(accepted, default=None),
        },
        "suspect_braking": {
            "events_referenced": len(suspects),
            "passages_with_suspect": sum(bool(r["SuspectBrakingEventIds"]) for r in rows),
        },
        "coverage": [
            {"Driver": driver, "RecordOrder": order, "ComplexId": complex_id, **dict(cell)}
            for (driver, order, complex_id), cell in sorted(coverage.items())
        ],
    }


def process_driving_features(season, round_number, *, force=False, settings=None, parameters=None):
    settings, parameters = settings or Settings(), parameters or FeatureParameters()
    key = SessionKey(season, round_number, "Q")
    root = settings.project_root
    selection = processed_qualifying_path(key, settings)
    processed = settings.data_dir / "processed"
    folder = processed / "driving_features" / key.partition / "Q"
    receipt = folder / "processing.json"
    output = folder / OUTPUT
    summary = {"season": season, "round": round_number, "session": "Q", "failures": []}
    selected = load_push_selection(selection, key, summary, braking_source._selection_failure)
    teams = _teams(selection, summary["selection_sha256"])
    inputs, telemetry, read_errors = [], {}, defaultdict(list)
    for item in selected:
        if item["errors"]:
            continue
        record, content = braking_source._read_telemetry(item, key, settings)
        inputs.append(record)
        try:
            if content is None:
                raise ValueError("Telemetria ausente, ilegível ou com aliases ambíguos")
            data = pd.read_parquet(BytesIO(content))
            identity = braking_source._verify_identity(data, item)
            telemetry[(identity["Driver"], identity["LapNumber"])] = data
        except (ValueError, KeyError, TypeError, OSError) as exc:
            read_errors[(item.get("Driver"), item.get("LapNumber"))].append(str(exc))

    def product(name):
        return processed / name / key.partition / "Q"

    sources = {}
    sources["complex_associations"], products, associations_receipt = _load_associations(
        product("complex_associations"), root, summary["selection_sha256"], inputs
    )
    refs = (associations_receipt or {}).get("source_inputs", {})
    regions = refs.get("complex_regions", {})
    sources["complex_regions"], regions_receipt = _load_source(
        product("complex_regions") / "processing.json", root, regions.get("sha256")
    )
    sources["complex_passages"], passages = _load_source(
        product("complex_regions") / "complex_passages.parquet",
        root,
        regions.get("output_sha256"),
        PASSAGE_SCHEMA,
    )
    region_refs = (regions_receipt or {}).get("source_inputs", {})
    sources["anchors"], anchors = _load_source(
        product("corner_mapping") / "corner_anchors.parquet",
        root,
        region_refs.get("anchors", {}).get("sha256"),
        marker_matching.ANCHOR_SCHEMA,
        ANCHOR_COLUMNS,
    )
    sources["marker_states"], markers = _load_source(
        product("corner_complexes") / "marker_states.parquet",
        root,
        region_refs.get("corner_complexes", {}).get("outputs", {}).get("marker_states.parquet"),
        complexes.SCHEMAS["marker_states.parquet"],
        MARKER_COLUMNS,
    )
    events_dir = product("events")
    sources["braking"], braking = _load_source(
        events_dir / "braking_events.parquet",
        root,
        refs.get("braking", {}).get("sha256"),
        braking_source.EVENT_SCHEMA,
        BRAKING_COLUMNS,
    )
    sources["throttle"], throttle = _load_source(
        events_dir / "throttle_events.parquet",
        root,
        refs.get("throttle", {}).get("sha256"),
        throttle_events.THROTTLE_SCHEMA,
        THROTTLE_COLUMNS,
    )
    sources["car_quality"], quality = _load_source(
        events_dir / "processing.json", root, refs.get("car_quality", {}).get("sha256")
    )
    source_limitations = [
        f"{kind}:unavailable_or_stale"
        for kind, provenance in sources.items()
        if provenance["status"] != "available"
    ]
    package_src = Path(inspect.getfile(Settings)).resolve().parents[2]
    implementation = {
        *Path(__file__).parent.glob("*.py"),
        Path(inspect.getfile(_implementation_current)),
        Path(inspect.getfile(_read)),
        Path(inspect.getfile(prepare_car)),
        Path(inspect.getfile(lap_features)),
        Path(inspect.getfile(load_push_selection)),
        Path(inspect.getfile(braking_source._read_telemetry)),
        Path(inspect.getfile(assess_car_quality)),
        Path(inspect.getfile(temporal_validation.validate_streams)),
        Path(inspect.getfile(throttle_events.valid_throttle)),
        Path(inspect.getfile(windows)),
    }
    provenance = {
        "algorithm_version": ALGORITHM_VERSION,
        "schema_version": SCHEMA_VERSION,
        "parameters": asdict(parameters),
        "selection_path": selection.relative_to(root).as_posix(),
        "selection_sha256": summary["selection_sha256"],
        "telemetry_inputs": inputs,
        "source_inputs": sources,
        "implementation_sha256": {
            "src/" + p.relative_to(package_src).as_posix(): _sha(p.read_bytes())
            for p in sorted(implementation)
        },
        "library_versions": {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "pyarrow": pa.__version__,
        },
    }
    fingerprint = _sha(json.dumps(json_value(provenance), sort_keys=True).encode())
    if not force and receipt.is_file():
        try:
            previous = read_json(receipt)
            if (
                previous.get("input_fingerprint") == fingerprint
                and previous.get("status") in ("success", "partial")
                and output.is_file()
                and previous.get("output_sha256", {}).get(OUTPUT) == _sha(output.read_bytes())
            ):
                logger.info("Driving features season=%s round=%s: skipped", season, round_number)
                return {**previous, "action": "skipped"}
        except (OSError, ValueError, TypeError, AttributeError):
            logger.warning("Recibo ilegível; regenerando %s", folder)
    laps = sorted(_by_lap(passages))
    rows, deltas = [], []
    if laps and not source_limitations:
        params = ComplexParameters(**associations_receipt["inherited_parameters"])
        car_quality = {
            (lap["Driver"], lap["LapNumber"]): lap.get("car_quality") or {}
            for lap in quality.get("laps", [])
        }
        anchors_by_lap = defaultdict(lambda: defaultdict(list))
        for row in anchors:
            corner = row["CornerNumber"], row["CornerLetter"] or ""
            anchors_by_lap[(row["Driver"], row["LapNumber"])][corner].append(row)
        marker_keys = {
            m["MarkerIndex"]: (m["MarkerNumber"], m["MarkerLetter"] or "") for m in markers
        }
        durations_by_lap, throttle_by_lap = defaultdict(dict), defaultdict(dict)
        for b in braking:
            durations_by_lap[(b["Driver"], b["LapNumber"])][b["EventNumber"]] = (
                b["BrakeDurationMinSeconds"],
                b["BrakeDurationMaxSeconds"],
            )
        for t in throttle:
            throttle_by_lap[(t["Driver"], t["LapNumber"])][(t["EventType"], t["EventNumber"])] = t
        events_by_lap = _by_lap(products["event_assignments"])
        minima_by_lap = _by_lap(products["minimum_assignments"])
        passages_by_lap = _by_lap(passages)
        for lap_key in laps:
            data = telemetry.get(lap_key)
            context = prepare_car(data, car_quality.get(lap_key, {}), params)
            frame = data.reset_index(drop=True) if data is not None else None
            samples = (
                speed_samples(context, frame, car_quality.get(lap_key))
                if frame is not None
                else None
            )
            lap_rows, lap_deltas = lap_features(
                team=teams.get(lap_key[0]),
                passages=passages_by_lap[lap_key],
                events=events_by_lap[lap_key],
                minima=minima_by_lap[lap_key],
                durations=durations_by_lap[lap_key],
                throttle=throttle_by_lap[lap_key],
                anchors=anchors_by_lap[lap_key],
                markers=marker_keys,
                samples=samples,
                params=parameters,
            )
            rows.extend(lap_rows)
            deltas.extend(lap_deltas)
        _check_integrity(rows, passages, products)
    # Sem push laps (ex.: Interlagos) ou sem fontes atuais, o produto fica vazio e tipado.
    table = pa.Table.from_pylist(json_value(rows), schema=FEATURE_SCHEMA)
    with atomic_target(output) as temporary:
        pq.write_table(table, temporary)
    core_missing = any(
        sources[name]["status"] != "available"
        for name in ("complex_associations", "complex_regions", "complex_passages")
    )
    partial = core_missing or (bool(laps) and bool(source_limitations or read_errors))
    summary.update(
        **provenance,
        input_fingerprint=fingerprint,
        generated_at=datetime.now(UTC).isoformat(),
        action="written",
        force=force,
        status="partial" if partial else "success",
        output_sha256={OUTPUT: _sha(output.read_bytes())},
        output_rows={OUTPUT: table.num_rows},
        source_limitations=source_limitations,
        telemetry_read_errors=[
            {"Driver": driver, "LapNumber": lap, "errors": errors}
            for (driver, lap), errors in sorted(read_errors.items(), key=str)
        ],
        audit={"push_laps": len(laps), **_session_audit(rows, deltas, parameters)}
        if laps and not source_limitations
        else {
            "reason": "no_selected_push_laps"
            if laps == [] and not core_missing
            else "sources_unavailable_or_stale",
            "push_laps": len(laps),
            "passages": 0,
        },
        methodology={
            "unit": "Uma linha por passagem da 5.3B (push lap × registro estrutural da 5.3A)",
            "associated_min_speed": "Menor MinSpeedKmh dos mínimos assigned e elegíveis da 5.4",
            "anchor_speed": "Menor Speed das amostras car válidas mais próximas dos anchors "
            "(critério de uso da 5.3B), a até max_anchor_speed_delta_seconds; exige amostra em "
            "todos os anchors do registro e passagem fora de insufficient_data; sem "
            "interpolação; exclui trechos congelados, throttle inválido e pontas de saltos "
            "implausíveis de Speed. Não é velocidade de apex",
            "brake_observed": "True com frenagem assigned, elegível e não suspeita; False com "
            "cobertura e sem frenagem; senão null (Unknown) com motivo",
            "brake_duration": "Soma dos brackets BrakeDurationMin/Max da 4.1; centro pelos "
            "pontos médios; null quando outra frenagem pode faltar no total",
            "lift_min_throttle": "Menor ThrottleMinPercent (4.2) das reduções atribuídas, só "
            "com BrakeObserved=False",
            "start_offset": "Início da janela operacional da 5.3B (Earliest/Latest) menos o "
            "primeiro anchor do registro; deslocamento temporal, não ponto de frenagem espacial",
            "recovery": "TimeToFullThrottle (4.2) da recuperação cujo retorno coincide com o "
            "FullThrottleReturn da 5.3B",
            "operational_duration": "Retorno ao pleno menos início da janela operacional; "
            "contexto, não feature de estilo",
            "suspect_braking": f"{SUSPECT} fica fora das métricas, auditável",
            "missing": "Ausência sempre null com status; sem zero, média ou imputação",
            "time": "SessionTime observado; sem Distance, interpolação ou resampling",
        },
    )
    write_json(summary, receipt, force=True)
    logger.info(
        "Driving features season=%s round=%s: %s rows=%s",
        season,
        round_number,
        summary["status"],
        table.num_rows,
    )
    return summary
