"""Integração offline da 5.4: fontes conferidas contra a 5.3A/5.3B, três produtos e recibo."""

import inspect
import json
import logging
from collections import Counter, defaultdict
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from f1_analysis.config.settings import Settings
from f1_analysis.processing.complex_associations.matching import (
    associate_lap,
    normalize_events,
    normalize_minima,
)
from f1_analysis.processing.complex_associations.parameters import (
    ALGORITHM_VERSION,
    SCHEMA_VERSION,
)
from f1_analysis.processing.complex_associations.schema import SCHEMAS
from f1_analysis.processing.complex_regions import parameters as regions
from f1_analysis.processing.complex_regions.pipeline import (
    _load_dependency,
    _raw_hashes,
    _read,
    _sha,
    _source_root,
)
from f1_analysis.processing.complex_regions.schema import PASSAGE_SCHEMA
from f1_analysis.processing.corner_complexes.full_throttle import prepare_car
from f1_analysis.processing.corner_complexes.parameters import ComplexParameters
from f1_analysis.processing.qualifying_laps import processed_qualifying_path
from f1_analysis.processing.speed_minima import detection
from f1_analysis.processing.telemetry import pipeline as braking_source
from f1_analysis.processing.telemetry import temporal_validation, throttle_events
from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.car_quality import assess_car_quality
from f1_analysis.utils.paths import SessionKey
from f1_analysis.utils.push_selection import load_push_selection
from f1_analysis.utils.storage import atomic_target, json_value, read_json, write_json

logger = logging.getLogger(__name__)
BRAKING_COLUMNS = [
    "Driver",
    "LapNumber",
    "EventNumber",
    "EventStatus",
    "EventLimitations",
    "BrakeStartEarliestSessionTimeSeconds",
    "BrakeStartLatestSessionTimeSeconds",
    "BrakeEndEarliestSessionTimeSeconds",
    "BrakeEndLatestSessionTimeSeconds",
]
THROTTLE_COLUMNS = [
    "Driver",
    "LapNumber",
    "EventType",
    "EventNumber",
    "EventStatus",
    "EventLimitations",
    "EventStartEarliestSessionTimeSeconds",
    "EventStartLatestSessionTimeSeconds",
    "EventEndEarliestSessionTimeSeconds",
    "EventEndLatestSessionTimeSeconds",
    "RelatedBrakeEventNumber",
    "OverlapOperationalSampleCount",
]
MINIMUM_COLUMNS = [
    "Driver",
    "LapNumber",
    "MinimumNumber",
    "MinSpeedKmh",
    "ProminenceKmh",
    "ProminenceClass",
    "MinimumStatus",
    "PlateauStartSessionTimeSeconds",
    "PlateauEndSessionTimeSeconds",
    "MinimumLimitations",
]


def _implementation_current(hashes):
    checkout = _source_root()
    for path, expected in hashes.items():
        current = checkout / path
        if not current.is_file() or _sha(current.read_bytes()) != expected:
            raise ValueError(f"Implementação mudou desde a execução: {path}")


def _load_regions(folder, root, selection_sha, inputs):
    """Recibo e passagens 5.3B atuais: mesma seleção, telemetrias, saída e implementação."""
    provenance, content = _read(folder / "processing.json", root)
    try:
        if content is None:
            raise ValueError("Recibo 5.3B ausente ou ilegível")
        receipt = json.loads(content)
        if receipt.get("status") not in ("success", "partial"):
            raise ValueError("Status 5.3B sem produto utilizável")
        versions = receipt.get("algorithm_version"), receipt.get("schema_version")
        if versions != (regions.ALGORITHM_VERSION, regions.SCHEMA_VERSION):
            raise ValueError("Versões 5.3B incompatíveis")
        if receipt.get("selection_sha256") != selection_sha:
            raise ValueError("Seleção de push laps mudou desde a 5.3B")
        if _raw_hashes(receipt.get("telemetry_inputs", [])) != _raw_hashes(inputs):
            raise ValueError("Telemetrias mudaram desde a 5.3B")
        _implementation_current(receipt["implementation_sha256"])
        data = (folder / "complex_passages.parquet").read_bytes()
        provenance["output_sha256"] = _sha(data)
        if receipt["output_sha256"].get("complex_passages.parquet") != _sha(data):
            raise ValueError("Saída 5.3B alterada após o recibo")
        table = pq.ParquetFile(BytesIO(data)).read()
        if not table.schema.equals(PASSAGE_SCHEMA, check_metadata=False) or (
            table.schema.metadata != PASSAGE_SCHEMA.metadata
        ):
            raise ValueError("Schema 5.3B incompatível")
        provenance["status"] = "available"
        return provenance, table.to_pylist(), receipt
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as exc:
        provenance.update(status="unavailable_or_stale", reason=str(exc))
        return provenance, [], None


def _by_lap(rows):
    grouped = defaultdict(list)
    for row in rows or []:
        grouped[(row["Driver"], row["LapNumber"])].append(row)
    return grouped


def _session_audit(event_rows, minimum_rows, passage_rows, lap_audits):
    def counts(rows, *keys):
        return dict(sorted(Counter(" / ".join(str(r[k]) for k in keys) for r in rows).items()))

    coverage = defaultdict(Counter)
    for row in passage_rows:
        cell = coverage[(row["Driver"], row["RecordOrder"], row["ComplexId"])]
        cell["Passages"] += 1
        for field in (
            "AssignedEventCount",
            "EligibleAssignedEventCount",
            "AmbiguousEventCount",
            "AssignedMinimumCount",
            "EligibleAssignedMinimumCount",
            "AmbiguousMinimumCount",
        ):
            cell[field] += row[field]
    contiguity = [entry for lap in lap_audits for entry in lap["contiguity"]]
    return {
        "passages": len(passage_rows),
        "events": len(event_rows),
        "minima": len(minimum_rows),
        "event_status_counts": counts(event_rows, "AssignmentStatus"),
        "event_type_status_counts": counts(event_rows, "EventType", "AssignmentStatus"),
        "event_method_counts": counts(
            [r for r in event_rows if r["AssignmentStatus"] == "assigned"], "AssignmentMethod"
        ),
        "event_reason_counts": counts(
            [r for r in event_rows if r["AssignmentStatus"] != "assigned"],
            "AssignmentStatus",
            "AssignmentReason",
        ),
        "event_limitation_counts": dict(
            sorted(Counter(f for r in event_rows for f in r["AssignmentLimitations"]).items())
        ),
        "eligible_assigned_events": sum(
            r["EventEligible"] for r in event_rows if r["AssignmentStatus"] == "assigned"
        ),
        "minimum_status_counts": counts(minimum_rows, "AssignmentStatus"),
        "minimum_class_status_counts": counts(minimum_rows, "ProminenceClass", "AssignmentStatus"),
        "minimum_method_counts": counts(
            [m for m in minimum_rows if m["AssignmentStatus"] == "assigned"], "AssignmentMethod"
        ),
        "minimum_reason_counts": counts(
            [m for m in minimum_rows if m["AssignmentStatus"] != "assigned"],
            "AssignmentStatus",
            "AssignmentReason",
        ),
        "contiguity_decisions": counts(contiguity, "Method", "Reason"),
        "disputed_episodes": sum(len(lap["disputed_episodes"]) for lap in lap_audits),
        "coverage": [
            {"Driver": driver, "RecordOrder": order, "ComplexId": complex_id, **dict(cell)}
            for (driver, order, complex_id), cell in sorted(coverage.items())
        ],
        "laps": lap_audits,
    }


def _check_integrity(event_rows, minimum_rows, passage_rows, passages):
    """Regras obrigatórias da etapa; violação indica defeito de implementação."""
    keys = Counter((r["Driver"], r["LapNumber"], r["EventId"]) for r in event_rows)
    if any(count > 1 for count in keys.values()):
        raise RuntimeError("Evento duplicado nas atribuições")
    keys = Counter((r["Driver"], r["LapNumber"], r["MinimumNumber"]) for r in minimum_rows)
    if any(count > 1 for count in keys.values()):
        raise RuntimeError("Mínimo duplicado nas atribuições")
    expected = Counter((p["Driver"], p["LapNumber"], p["ComplexId"]) for p in passages)
    produced = Counter((p["Driver"], p["LapNumber"], p["ComplexId"]) for p in passage_rows)
    if expected != produced or any(count > 1 for count in produced.values()):
        raise RuntimeError("Passagens 5.3B ausentes ou repetidas")
    valid = set(expected)
    for row in event_rows + minimum_rows:
        ids = {row["AssignedComplexId"]} - {None} | set(row["CandidateComplexIds"])
        if any((row["Driver"], row["LapNumber"], c) not in valid for c in ids):
            raise RuntimeError("ComplexId sem passagem correspondente na volta")
        if row["AssignmentStatus"] == "assigned" and row["AssignedComplexId"] is None:
            raise RuntimeError("Atribuição sem passagem")
        if row["AssignmentStatus"] != "assigned" and row["AssignedComplexId"] is not None:
            raise RuntimeError("Passagem atribuída fora do status assigned")


def process_complex_associations(season, round_number, *, force=False, settings=None):
    settings = settings or Settings()
    key = SessionKey(season, round_number, "Q")
    root = settings.project_root
    selection = processed_qualifying_path(key, settings)
    processed = settings.data_dir / "processed"
    folder = processed / "complex_associations" / key.partition / "Q"
    receipt = folder / "processing.json"
    summary = {"season": season, "round": round_number, "session": "Q", "failures": []}
    selected = load_push_selection(selection, key, summary, braking_source._selection_failure)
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
    sources["complex_regions"], passages, regions_receipt = _load_regions(
        product("complex_regions"), root, summary["selection_sha256"], inputs
    )
    refs = (regions_receipt or {}).get("source_inputs", {})
    sources["corner_complexes"], complexes_receipt = _load_dependency(
        product("corner_complexes") / "processing.json",
        root,
        refs.get("corner_complexes", {}).get("sha256"),
    )
    if complexes_receipt is not None:
        try:
            _implementation_current(complexes_receipt["implementation_sha256"])
        except (KeyError, ValueError, OSError) as exc:
            sources["corner_complexes"].update(status="unavailable_or_stale", reason=str(exc))
            complexes_receipt = None
    events_refs = (complexes_receipt or {}).get("source_inputs", {})
    events_dir = product("events")
    sources["braking"], braking = _load_dependency(
        events_dir / "braking_events.parquet",
        root,
        events_refs.get("braking", {}).get("sha256"),
        braking_source.EVENT_SCHEMA,
        BRAKING_COLUMNS,
    )
    sources["throttle"], throttle = _load_dependency(
        events_dir / "throttle_events.parquet",
        root,
        events_refs.get("throttle", {}).get("sha256"),
        throttle_events.THROTTLE_SCHEMA,
        THROTTLE_COLUMNS,
    )
    sources["minima"], minima = _load_dependency(
        product("speed_minima") / "speed_minima.parquet",
        root,
        refs.get("minima", {}).get("sha256"),
        detection.MINIMUM_SCHEMA,
        MINIMUM_COLUMNS,
    )
    sources["car_quality"], quality = _load_dependency(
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
        Path(inspect.getfile(_load_dependency)),
        Path(inspect.getfile(prepare_car)),
        Path(inspect.getfile(load_push_selection)),
        Path(inspect.getfile(braking_source._read_telemetry)),
        Path(inspect.getfile(assess_car_quality)),
        Path(inspect.getfile(temporal_validation.validate_streams)),
        Path(inspect.getfile(throttle_events.valid_throttle)),
    }
    provenance = {
        "algorithm_version": ALGORITHM_VERSION,
        "schema_version": SCHEMA_VERSION,
        "inherited_parameters": (regions_receipt or {}).get("inherited_parameters"),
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
                and all(
                    (folder / name).is_file()
                    and previous.get("output_sha256", {}).get(name)
                    == _sha((folder / name).read_bytes())
                    for name in SCHEMAS
                )
            ):
                logger.info(
                    "Complex associations season=%s round=%s: skipped", season, round_number
                )
                return {**previous, "action": "skipped"}
        except (OSError, ValueError, TypeError, AttributeError):
            logger.warning("Recibo ilegível; regenerando %s", folder)
    laps = [
        {field: lap[field] for field in IDENTITY_FIELDS}
        for lap in (complexes_receipt or {}).get("laps", [])
    ]
    products = {name: [] for name in SCHEMAS}
    lap_audits = []
    if laps and not source_limitations:
        params = ComplexParameters(**regions_receipt["inherited_parameters"])
        audits = {(a["Driver"], a["LapNumber"]): a for a in complexes_receipt["audit"]["laps"]}
        car_quality = {
            (lap["Driver"], lap["LapNumber"]): lap.get("car_quality") or {}
            for lap in quality.get("laps", [])
        }
        braking_by_lap, throttle_by_lap = _by_lap(braking), _by_lap(throttle)
        minima_by_lap, passages_by_lap = _by_lap(minima), _by_lap(passages)
        for lap in laps:
            lap_key = lap["Driver"], lap["LapNumber"]
            cache = {}

            def load_context(lap_key=lap_key, cache=cache):
                # Amostras car só são preparadas quando a contiguidade precisa delas.
                if "context" not in cache:
                    cache["context"] = prepare_car(
                        telemetry.get(lap_key), car_quality.get(lap_key, {}), params
                    )
                return cache["context"]

            event_rows, minimum_rows, passage_rows, lap_audit = associate_lap(
                identity=lap,
                events=normalize_events(braking_by_lap[lap_key], throttle_by_lap[lap_key]),
                minima=normalize_minima(minima_by_lap[lap_key]),
                audit=audits[lap_key],
                passages=passages_by_lap[lap_key],
                load_context=load_context,
                params=params,
            )
            products["event_assignments.parquet"].extend(event_rows)
            products["minimum_assignments.parquet"].extend(minimum_rows)
            products["passage_associations.parquet"].extend(passage_rows)
            lap_audits.append(lap_audit)
        _check_integrity(
            products["event_assignments.parquet"],
            products["minimum_assignments.parquet"],
            products["passage_associations.parquet"],
            passages,
        )
    # Sem push laps (ex.: Interlagos) ou sem fontes atuais, os produtos ficam vazios e tipados.
    output_hashes, output_rows = {}, {}
    for name, schema in SCHEMAS.items():
        table = pa.Table.from_pylist(json_value(products[name]), schema=schema)
        output = folder / name
        with atomic_target(output) as temporary:
            pq.write_table(table, temporary)
        output_hashes[name], output_rows[name] = _sha(output.read_bytes()), table.num_rows
    regions_missing = sources["complex_regions"]["status"] != "available"
    partial = regions_missing or (bool(laps) and bool(source_limitations or read_errors))
    summary.update(
        **provenance,
        input_fingerprint=fingerprint,
        generated_at=datetime.now(UTC).isoformat(),
        action="written",
        force=force,
        status="partial" if partial else "success",
        output_sha256=output_hashes,
        output_rows=output_rows,
        source_limitations=source_limitations,
        telemetry_read_errors=[
            {"Driver": driver, "LapNumber": lap, "errors": errors}
            for (driver, lap), errors in sorted(read_errors.items(), key=str)
        ],
        audit=_session_audit(
            products["event_assignments.parquet"],
            products["minimum_assignments.parquet"],
            products["passage_associations.parquet"],
            lap_audits,
        )
        if laps and not source_limitations
        else {
            "reason": "no_selected_push_laps"
            if laps == [] and not regions_missing and complexes_receipt is not None
            else "sources_unavailable_or_stale",
            "selected_laps": len(laps),
        },
        methodology={
            "basis": "Junção evento → episódio 5.3A (EventIds) → passagem 5.3B "
            "(OperationalEpisodeIds); identidade <EventType>:<EventNumber>",
            "exclusion": "Eventos com tokens de exclusão da 4.x ficam sem atribuição",
            "candidates": "Episódio candidato elegível segue a janela operacional não separada "
            "por pleno sustentado (limiares herdados da 5.3A); duas passagens: ambíguo",
            "disputes": "Episódios disputados entre grupos ficam ambíguos; sem desempate",
            "outside": "Evento fora de episódios: só dentro de uma única janela operacional",
            "overlap": "Overlap segue a frenagem relacionada quando ela tem passagem única",
            "suspect_braking": "Frenagem só com acelerador pleno (auditoria 5.3A) recebe a "
            "limitação braking_only_at_full_throttle; status e elegibilidade não mudam",
            "minima": "Janela operacional única; sem janela operacional, janela local só em "
            "passagens not_detected/shared_with_neighbor; em insufficient_data o mínimo fica "
            "unassigned com a passagem candidata (a cobertura não filtra; qualidade em "
            "MinimumEligible)",
            "eligibility": "EventEligible: não excluído e complete; MinimumEligible: complete",
            "time": "SessionTime observado; sem Distance, interpolação ou novos detectores",
        },
    )
    write_json(summary, receipt, force=True)
    logger.info(
        "Complex associations season=%s round=%s: %s %s",
        season,
        round_number,
        summary["status"],
        output_rows,
    )
    return summary
