"""Integração offline da 5.3B: fontes 5.3A verificadas, produto tipado e recibo atômico."""

import hashlib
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
from f1_analysis.processing.complex_regions.parameters import (
    ALGORITHM_VERSION,
    SCHEMA_VERSION,
    RegionParameters,
)
from f1_analysis.processing.complex_regions.schema import PASSAGE_SCHEMA
from f1_analysis.processing.complex_regions.windows import build_passages
from f1_analysis.processing.corner_complexes import analysis as complexes
from f1_analysis.processing.corner_complexes.full_throttle import prepare_car
from f1_analysis.processing.corner_complexes.parameters import ComplexParameters
from f1_analysis.processing.corner_mapping import marker_matching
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
OUTPUT = "complex_passages.parquet"
ANCHOR_COLUMNS = [
    "Driver",
    "LapNumber",
    "CornerNumber",
    "CornerLetter",
    "PositionSessionTimeSeconds",
    "PositionRawRowIndex",
    "MappingStatus",
    "MappingLimitations",
]
MINIMUM_COLUMNS = ["Driver", "LapNumber", "MinimumNumber", "PlateauStartSessionTimeSeconds"]
# Falhas por volta que impedem a passagem e tornam a sessão parcial.
BLOCKING_LAP_ISSUES = {
    "missing_corner_complexes_audit",
    "missing_telemetry",
    "anchor_source_mismatch",
    "episode_sample_mismatch",
    "invalid_car_session_clock",
    "car_quality_unavailable",
}


def _sha(content):
    return hashlib.sha256(content).hexdigest()


def _read(path, root):
    """Hash do conteúdo lido; o erro é registrado sem caminho absoluto (fingerprint estável)."""
    provenance = {"path": path.relative_to(root).as_posix(), "sha256": None}
    try:
        content = path.read_bytes()
    except OSError as exc:
        provenance["error"] = type(exc).__name__
        return provenance, None
    provenance["sha256"] = _sha(content)
    return provenance, content


def _raw_hashes(inputs):
    return {f["path"]: f["sha256"] for source in inputs for f in source["files"]}


def _source_root():
    """Raiz do checkout em que os hashes de implementação da 5.3A foram registrados."""
    return Path(inspect.getfile(Settings)).resolve().parents[3]


def _load_complexes(folder, root, selection_sha, inputs):
    """Recibo e produtos 5.3A atuais: mesma seleção, telemetrias, saídas e implementação."""
    provenance, content = _read(folder / "processing.json", root)
    provenance["outputs"] = {}
    try:
        if content is None:
            raise ValueError("Recibo 5.3A ausente ou ilegível")
        receipt = json.loads(content)
        if receipt.get("status") not in ("success", "partial"):
            raise ValueError("Status 5.3A sem produtos utilizáveis")
        versions = receipt.get("algorithm_version"), receipt.get("schema_version")
        if versions != (complexes.ALGORITHM_VERSION, complexes.SCHEMA_VERSION):
            raise ValueError("Versões 5.3A incompatíveis")
        if receipt.get("selection_sha256") != selection_sha:
            raise ValueError("Seleção de push laps mudou desde a 5.3A")
        if _raw_hashes(receipt.get("telemetry_inputs", [])) != _raw_hashes(inputs):
            raise ValueError("Telemetrias mudaram desde a 5.3A")
        checkout = _source_root()
        for path, expected in receipt["implementation_sha256"].items():
            current = checkout / path
            if not current.is_file() or _sha(current.read_bytes()) != expected:
                raise ValueError(f"Implementação 5.3A mudou desde a execução: {path}")
        products = {}
        for name, schema in complexes.SCHEMAS.items():
            data = (folder / name).read_bytes()
            provenance["outputs"][name] = _sha(data)
            if receipt["output_sha256"].get(name) != provenance["outputs"][name]:
                raise ValueError(f"Saída 5.3A alterada após o recibo: {name}")
            table = pq.ParquetFile(BytesIO(data)).read()
            if not table.schema.equals(schema, check_metadata=False) or (
                table.schema.metadata != schema.metadata
            ):
                raise ValueError(f"Schema 5.3A incompatível: {name}")
            products[name] = table.to_pylist()
        provenance["status"] = "available"
        return provenance, products, receipt
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as exc:
        provenance.update(status="unavailable_or_stale", reason=str(exc))
        return provenance, {}, None


def _load_dependency(path, root, expected_sha, schema=None, columns=None):
    """Dependência idêntica à consumida pela 5.3A (mesmo hash); leitura somente local."""
    provenance, content = _read(path, root)
    try:
        if content is None or expected_sha is None:
            raise ValueError("Fonte ausente ou sem hash de referência na 5.3A")
        if provenance["sha256"] != expected_sha:
            raise ValueError("Fonte difere da versão consumida pela 5.3A")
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


def _coverage(rows):
    """Cobertura por piloto e registro: qualidade e intervenção observada."""
    table = defaultdict(Counter)
    labels = {}
    for row in rows:
        key = row["Driver"], row["RecordOrder"], row["ComplexId"]
        labels[key] = "/".join(row["MarkerLabels"])
        table[key]["Laps"] += 1
        table[key][row["PassageQualityStatus"]] += 1
        table[key]["intervention:" + row["InterventionStatus"]] += 1
    return [
        {"Driver": driver, "ComplexId": complex_id, "Markers": labels[key], **dict(counts)}
        for key, counts in sorted(table.items())
        for driver, _, complex_id in [key]
    ]


def _session_audit(rows, laps, records, lap_audits):
    shared = [e for lap in lap_audits for e in lap["shared_episodes"]]
    observed = [r for r in rows if r["InterventionStatus"] == "observed"]
    return {
        "selected_laps": len(laps),
        "records": [
            {
                "RecordOrder": order,
                "ComplexId": r["ComplexId"],
                "RowType": r["RowType"],
                "IdentificationStatus": r["IdentificationStatus"],
                "MarkerLabels": r["MarkerLabels"],
            }
            for order, r in enumerate(sorted(records, key=lambda r: r["FirstMarkerIndex"]), 1)
        ],
        "expected_rows": len(laps) * len(records),
        "rows": len(rows),
        "quality_status_counts": dict(Counter(r["PassageQualityStatus"] for r in rows)),
        "intervention_status_counts": dict(Counter(r["InterventionStatus"] for r in rows)),
        "operational_windows": len(observed),
        "multi_episode_windows": sum(len(r["OperationalEpisodeIds"]) > 1 for r in observed),
        "sustained_return_confirmed": sum(bool(r["SustainedFullThrottleConfirmed"]) for r in rows),
        "left_censored": sum(bool(r["LeftCensored"]) for r in rows),
        "right_censored": sum(bool(r["RightCensored"]) for r in rows),
        "crosses_reference_start": sum(bool(r["CrossesReferenceStart"]) for r in rows),
        "crosses_reference_end": sum(bool(r["CrossesReferenceEnd"]) for r in rows),
        "shared_episodes": {
            "total": len(shared),
            **dict(Counter(e["Resolution"] for e in shared)),
        },
        "limitation_counts": dict(
            sorted(Counter(flag for r in rows for flag in r["QualityLimitations"]).items())
        ),
        "coverage": _coverage(rows),
        "laps": lap_audits,
    }


def process_complex_regions(season, round_number, *, force=False, settings=None, parameters=None):
    settings, parameters = settings or Settings(), parameters or RegionParameters()
    key = SessionKey(season, round_number, "Q")
    root = settings.project_root
    selection = processed_qualifying_path(key, settings)
    processed = settings.data_dir / "processed"
    folder = processed / "complex_regions" / key.partition / "Q"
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
    source, products, complexes_receipt = _load_complexes(
        processed / "corner_complexes" / key.partition / "Q",
        root,
        summary["selection_sha256"],
        inputs,
    )
    sources = {"corner_complexes": source}
    references = (complexes_receipt or {}).get("source_inputs", {})
    anchors = minima = quality = None
    sources["anchors"], anchors = _load_dependency(
        processed / "corner_mapping" / key.partition / "Q" / "corner_anchors.parquet",
        root,
        references.get("anchors", {}).get("sha256"),
        marker_matching.ANCHOR_SCHEMA,
        ANCHOR_COLUMNS,
    )
    sources["minima"], minima = _load_dependency(
        processed / "speed_minima" / key.partition / "Q" / "speed_minima.parquet",
        root,
        references.get("minima", {}).get("sha256"),
        detection.MINIMUM_SCHEMA,
        MINIMUM_COLUMNS,
    )
    sources["car_quality"], quality = _load_dependency(
        processed / "events" / key.partition / "Q" / "processing.json",
        root,
        references.get("braking", {}).get("receipt_sha256"),
    )
    source_limitations = [
        f"{kind}:unavailable_or_stale"
        for kind, provenance in sources.items()
        if provenance["status"] != "available"
    ]
    package_src = Path(inspect.getfile(Settings)).resolve().parents[2]
    implementation = {
        *Path(__file__).parent.glob("*.py"),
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
        "parameters": asdict(parameters),
        "inherited_parameters": (complexes_receipt or {}).get("parameters"),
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
    output = folder / OUTPUT
    if not force and receipt.is_file():
        try:
            previous = read_json(receipt)
            if (
                previous.get("input_fingerprint") == fingerprint
                and previous.get("status") in ("success", "partial")
                and output.is_file()
                and previous.get("output_sha256", {}).get(OUTPUT) == _sha(output.read_bytes())
            ):
                logger.info("Complex regions season=%s round=%s: skipped", season, round_number)
                return {**previous, "action": "skipped"}
        except (OSError, ValueError, TypeError, AttributeError):
            logger.warning("Recibo ilegível; regenerando %s", folder)
    laps = [
        {field: lap[field] for field in IDENTITY_FIELDS}
        for lap in (complexes_receipt or {}).get("laps", [])
    ]
    records = products.get("corner_complexes.parquet", [])
    rows, lap_audits = [], []
    if not source_limitations and laps:
        car_quality = {
            (lap["Driver"], lap["LapNumber"]): lap.get("car_quality") or {}
            for lap in quality.get("laps", [])
        }
        rows, lap_audits = build_passages(
            laps=laps,
            records=records,
            markers=products["marker_states.parquet"],
            audits=complexes_receipt["audit"]["laps"],
            anchors=anchors,
            minima=minima,
            telemetry=telemetry,
            car_quality=car_quality,
            complex_parameters=ComplexParameters(**complexes_receipt["parameters"]),
            parameters=parameters,
            identity={"Season": season, "Round": round_number, "Session": "Q"},
        )
    # Sem push laps (ex.: Interlagos molhado) ou sem fontes atuais, o produto fica vazio e tipado.
    table = pa.Table.from_pylist(json_value(rows), schema=PASSAGE_SCHEMA)
    with atomic_target(output) as temporary:
        pq.write_table(table, temporary)
    blocking = sorted(
        {flag for lap in lap_audits for flag in lap["limitations"] if flag in BLOCKING_LAP_ISSUES}
    )
    # Como na 5.3A, fontes ausentes só tornam a sessão parcial quando há voltas a processar;
    # sem o recibo 5.3A atual, nem as voltas são conhecidas.
    complexes_missing = sources["corner_complexes"]["status"] != "available"
    partial = complexes_missing or (
        bool(laps) and bool(source_limitations or blocking or read_errors)
    )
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
        blocking_lap_issues=blocking,
        telemetry_read_errors=[
            {"Driver": driver, "LapNumber": lap, "errors": errors}
            for (driver, lap), errors in sorted(read_errors.items(), key=str)
        ],
        audit=_session_audit(rows, laps, records, lap_audits)
        if laps and not source_limitations
        else {
            "reason": "no_selected_push_laps"
            if laps == [] and not complexes_missing
            else "sources_unavailable_or_stale",
            "selected_laps": len(laps),
            "rows": 0,
        },
        methodology={
            "unit": "Uma linha por push lap × registro estrutural da 5.3A (complexo ou passagem)",
            "reference": "Pontos médios temporais entre anchors externos vizinhos; limite "
            "computacional de atribuição, não entrada/saída física. Extremos limitados pela volta",
            "local": "Primeiro/último anchor ± anchor_context_seconds, dentro da referência",
            "operational": "União dos episódios 5.3A associados aos marcadores na volta; início "
            "na primeira amostra de intervenção, retorno na primeira amostra plena",
            "sustained": "Confirmação do pleno (limiares herdados da 5.3A) separada do retorno",
            "intervention": "Observação por volta; passagens cedem episódios compartilhados a "
            "grupos; disputas entre grupos ficam não resolvidas para a 5.4",
            "quality": "complete/partial/insufficient_data, independente do status estrutural",
            "time": "SessionTime observado; sem Distance, interpolação ou resampling",
        },
    )
    write_json(summary, receipt, force=True)
    logger.info(
        "Complex regions season=%s round=%s: %s rows=%s",
        season,
        round_number,
        summary["status"],
        table.num_rows,
    )
    return summary
