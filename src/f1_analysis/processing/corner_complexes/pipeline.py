"""Integração offline da 5.3A: fontes verificadas, produtos tipados e recibo atômico."""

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
from f1_analysis.processing.corner_complexes.analysis import (
    ALGORITHM_VERSION,
    SCHEMA_VERSION,
    SCHEMAS,
    analyze_session,
)
from f1_analysis.processing.corner_complexes.parameters import ComplexParameters
from f1_analysis.processing.corner_mapping import marker_matching
from f1_analysis.processing.qualifying_laps import processed_qualifying_path
from f1_analysis.processing.speed_minima import detection
from f1_analysis.processing.telemetry import pipeline as braking_source
from f1_analysis.processing.telemetry import temporal_validation, throttle_events
from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.car_quality import CarQualityParameters, assess_car_quality
from f1_analysis.utils.paths import SessionKey, circuit_path
from f1_analysis.utils.push_selection import _identity_keys, load_push_selection
from f1_analysis.utils.storage import atomic_target, json_value, read_json, write_json

logger = logging.getLogger(__name__)


def _sha(content):
    return hashlib.sha256(content).hexdigest()


def _read_source(path, root):
    provenance = {"path": path.relative_to(root).as_posix(), "sha256": None}
    try:
        content = path.read_bytes()
        provenance["sha256"] = _sha(content)
        return provenance, content
    except OSError as exc:
        provenance["error"] = str(exc)
        return provenance, None


def _raw_hashes(inputs):
    return {f["path"]: f["sha256"] for source in inputs for f in source["files"]}


def _load_product(path, receipt, root, schema, versions, selection_sha, inputs):
    provenance, content = _read_source(path, root)
    receipt_provenance, receipt_content = _read_source(receipt, root)
    provenance.update(
        receipt_path=receipt_provenance["path"],
        receipt_sha256=receipt_provenance["sha256"],
    )
    try:
        if content is None or receipt_content is None:
            raise ValueError("Produto ou recibo ausente/ilegível")
        metadata = json.loads(receipt_content)
        if (
            metadata["selection_sha256"] != selection_sha
            or _raw_hashes(metadata["telemetry_inputs"]) != _raw_hashes(inputs)
            or metadata["output_sha256"] != provenance["sha256"]
            or (metadata["algorithm_version"], metadata["schema_version"]) != versions
            or metadata["status"] not in ("success", "partial")
        ):
            raise ValueError("Seleção, telemetrias, saída, versões ou status incompatíveis")
        table = pq.ParquetFile(BytesIO(content)).read()
        # Arrow normaliza list<item> para list<element> no round-trip Parquet.
        if not table.schema.equals(schema, check_metadata=False) or table.schema.metadata != (
            schema.metadata
        ):
            raise ValueError("Schema do produto incompatível")
        provenance["status"] = "available"
        return provenance, table.to_pylist(), metadata
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as exc:
        provenance.update(status="unavailable_or_stale", reason=str(exc))
        return provenance, [], None


def _invalidate(sources, kind, reason):
    provenance, _, _ = sources[kind]
    provenance.update(status="unavailable_or_stale", reason=reason)
    sources[kind] = provenance, [], None


def _validate_dependencies(sources, circuit_sha, quality_hash):
    """Não confunda mudança de recibo com igualdade dos dados que ele descreve."""
    anchor_metadata = sources["anchors"][2]
    if anchor_metadata is not None and anchor_metadata.get("circuit_sha256") != circuit_sha:
        _invalidate(sources, "anchors", "Circuito mudou desde o mapeamento")
    quality_reference = None
    for kind in ("braking", "throttle"):
        metadata = sources[kind][2]
        if metadata is None:
            continue
        try:
            parameters = asdict(CarQualityParameters(**metadata["car_quality_parameters"]))
            reference = {
                "parameters": parameters,
                "implementation_sha256": metadata["car_quality_implementation_sha256"],
                "max_gap_seconds": metadata["parameters"]["max_gap_seconds"],
            }
            if reference["implementation_sha256"] != quality_hash:
                raise ValueError("Implementação de qualidade car desatualizada")
            if quality_reference is not None and reference != quality_reference:
                raise ValueError("Qualidade car divergente entre as fontes 4.1/4.2")
            quality_reference = reference
        except (KeyError, TypeError, ValueError) as exc:
            _invalidate(sources, kind, str(exc))
    throttle_metadata = sources["throttle"][2]
    if throttle_metadata is not None and (
        throttle_metadata.get("braking_input", {}).get("braking_events.parquet")
        != sources["braking"][0]["sha256"]
    ):
        _invalidate(sources, "throttle", "Associações 4.2 usam outra versão das frenagens")
    minimum_metadata = sources["minima"][2]
    if minimum_metadata is not None:
        try:
            if (
                minimum_metadata.get("implementation_sha256", {}).get(
                    "processing/telemetry/car_quality.py"
                )
                != quality_hash
            ):
                raise ValueError("Mínimos usam implementação car_quality desatualizada")
            minimum_quality = asdict(
                detection.car_quality_parameters(
                    detection.MinimumParameters(**minimum_metadata["parameters"])
                )
            )
            if quality_reference is None or minimum_quality != quality_reference["parameters"]:
                raise ValueError("Mínimos e eventos usam parâmetros car_quality distintos")
            if (
                minimum_metadata["parameters"]["max_gap_seconds"]
                != (quality_reference["max_gap_seconds"])
            ):
                raise ValueError("Mínimos e eventos usam cobertura car_quality distinta")
            for kind in ("anchors", "braking", "throttle"):
                previous = minimum_metadata["context_inputs"][kind]
                current = sources[kind][0]
                if (
                    previous.get("status") != "available"
                    or current.get("status") != "available"
                    or previous["sha256"] != current["sha256"]
                    or previous["path"] != current["path"]
                ):
                    raise ValueError(f"Contexto dos mínimos ausente/desatualizado: {kind}")
        except (KeyError, TypeError, ValueError) as exc:
            _invalidate(sources, "minima", str(exc))
    return quality_reference


def _lap_key(identity):
    return identity["Driver"], identity["LapNumber"]


def _lap_audits(sources, laps, limitations):
    quality_audits = {}
    for identity in laps:
        key = _lap_key(identity)
        audits = {}
        for kind, (_, _, metadata) in sources.items():
            if metadata is None:
                continue
            matching = [
                a
                for a in metadata.get("laps", [])
                if all(a.get(field) == identity[field] for field in IDENTITY_FIELDS)
            ]
            if len(matching) != 1 or matching[0].get("errors"):
                limitations[key].append(f"{kind}:lap_receipt_missing_or_failed")
            else:
                audits[kind] = matching[0]
        quality = audits.get("braking", {}).get("car_quality")
        throttle_quality = audits.get("throttle", {}).get("car_quality")
        minimum_quality = audits.get("minima", {}).get("validation", {}).get("car_quality")
        if quality is None or quality.get("status") != "available":
            limitations[key].append("car_quality_unavailable")
        elif quality != throttle_quality or quality != minimum_quality:
            limitations[key].append("inconsistent_car_quality_audits")
        else:
            quality_audits[key] = quality
    return quality_audits


def process_corner_complexes(season, round_number, *, force=False, settings=None, parameters=None):
    settings, parameters = settings or Settings(), parameters or ComplexParameters()
    key = SessionKey(season, round_number, "Q")
    root = settings.project_root
    selection = processed_qualifying_path(key, settings)
    folder = settings.data_dir / "processed" / "corner_complexes" / key.partition / "Q"
    receipt = folder / "processing.json"
    summary = {"season": season, "round": round_number, "session": "Q", "failures": []}
    selected = load_push_selection(selection, key, summary, braking_source._selection_failure)
    inputs, laps, telemetry, lap_limitations = [], [], {}, defaultdict(list)
    selected_identities, rejected_selection_rows = [], []
    for item in selected:
        identity = {field: item[field] for field in IDENTITY_FIELDS}
        errors = list(item["errors"])
        if not errors:
            record, content = braking_source._read_telemetry(item, key, settings)
            inputs.append(record)
            try:
                if content is None:
                    raise ValueError("Telemetria ausente, ilegível ou com aliases ambíguos")
                data = pd.read_parquet(BytesIO(content))
                identity = braking_source._verify_identity(data, item)
                telemetry[_lap_key(identity)] = data
            except (ValueError, KeyError, TypeError, OSError) as exc:
                errors.append(str(exc))
        laps.append(identity)
        selected_identities.append((item["selection_row"], identity))
        lap_limitations[_lap_key(identity)].extend(errors)
    counts = Counter(k for identity in laps for k in _identity_keys(identity))
    laps = []
    for selection_row, identity in selected_identities:
        rejection = []
        if any(counts[k] > 1 for k in _identity_keys(identity)):
            rejection.append("duplicate_resolved_identity")
        if (
            not all(
                isinstance(identity.get(field), str) and identity[field]
                for field in ("Driver", "DriverNumber", "Session", "QualifyingSegment")
            )
            or type(identity.get("LapNumber")) is not int
            or identity["LapNumber"] < 1
        ):
            rejection.append("incomplete_resolved_identity")
        if rejection:
            rejected_selection_rows.append(
                {
                    **identity,
                    "selection_row": selection_row,
                    "limitations": sorted(set(rejection + lap_limitations[_lap_key(identity)])),
                }
            )
        else:
            laps.append(identity)
    circuit_provenance, content = _read_source(circuit_path(key, settings), root)
    source_limitations = []
    circuit_available = False
    try:
        if content is None:
            raise ValueError("Circuito ausente")
        circuit = pq.ParquetFile(BytesIO(content)).read().to_pandas()
        if circuit.empty or not circuit.columns.is_unique:
            raise ValueError("Circuito vazio ou com colunas duplicadas")
        circuit_available = True
    except (ValueError, TypeError, OSError) as exc:
        circuit = pd.DataFrame()
        source_limitations.append("circuit_unavailable")
        circuit_provenance["error"] = str(exc)
    sources = {}
    for kind, directory, filename, receipt_name, module, schema in (
        (
            "braking",
            "events",
            "braking_events.parquet",
            "processing.json",
            braking_source,
            braking_source.EVENT_SCHEMA,
        ),
        (
            "throttle",
            "events",
            "throttle_events.parquet",
            "throttle_processing.json",
            throttle_events,
            throttle_events.THROTTLE_SCHEMA,
        ),
        (
            "anchors",
            "corner_mapping",
            "corner_anchors.parquet",
            "processing.json",
            marker_matching,
            marker_matching.ANCHOR_SCHEMA,
        ),
        (
            "minima",
            "speed_minima",
            "speed_minima.parquet",
            "processing.json",
            detection,
            detection.MINIMUM_SCHEMA,
        ),
    ):
        base = settings.data_dir / "processed" / directory / key.partition / "Q"
        sources[kind] = _load_product(
            base / filename,
            base / receipt_name,
            root,
            schema,
            (module.ALGORITHM_VERSION, module.SCHEMA_VERSION),
            summary["selection_sha256"],
            inputs,
        )
    quality_path = Path(inspect.getfile(assess_car_quality))
    quality_reference = _validate_dependencies(
        sources, circuit_provenance["sha256"], _sha(quality_path.read_bytes())
    )
    source_limitations.extend(
        f"{kind}:unavailable_or_stale"
        for kind, (provenance, _, _) in sources.items()
        if provenance["status"] != "available"
    )
    quality_audits = _lap_audits(sources, laps, lap_limitations)
    implementation = {
        *Path(__file__).parent.glob("*.py"),
        quality_path,
        Path(inspect.getfile(load_push_selection)),
        Path(inspect.getfile(braking_source._read_telemetry)),
        Path(inspect.getfile(marker_matching.prepare_markers)),
        Path(inspect.getfile(temporal_validation.validate_streams)),
        Path(inspect.getfile(throttle_events.valid_throttle)),
    }
    package_src = Path(inspect.getfile(Settings)).resolve().parents[2]
    provenance = {
        "algorithm_version": ALGORITHM_VERSION,
        "schema_version": SCHEMA_VERSION,
        "parameters": asdict(parameters),
        "car_quality_reference": quality_reference,
        "selection_path": selection.relative_to(root).as_posix(),
        "selection_sha256": summary["selection_sha256"],
        "circuit_input": circuit_provenance,
        "telemetry_inputs": inputs,
        "source_inputs": {kind: value[0] for kind, value in sources.items()},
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
                logger.info("Corner complexes season=%s round=%s: skipped", season, round_number)
                return {**previous, "action": "skipped"}
        except (OSError, ValueError, TypeError, AttributeError):
            logger.warning("Recibo ilegível; regenerando %s", folder)
    # Sem push laps, os cinco produtos ficam vazios, inclusive para Interlagos molhado.
    if laps and circuit_available:
        products, audit = analyze_session(
            laps=laps,
            circuit=circuit,
            telemetry=telemetry,
            braking=sources["braking"][1],
            throttle=sources["throttle"][1],
            anchors=sources["anchors"][1],
            minima=sources["minima"][1],
            quality_audits=quality_audits,
            parameters=parameters,
            identity={"Season": season, "Round": round_number, "Session": "Q"},
            source_limitations=source_limitations,
            lap_limitations=dict(lap_limitations),
            anchor_parameters=(sources["anchors"][2] or {}).get("parameters"),
        )
    elif laps:
        products, audit = (
            {name: [] for name in SCHEMAS},
            {"reason": "circuit_unavailable", "selected_laps": len(laps), "laps": []},
        )
    else:
        products, audit = (
            {name: [] for name in SCHEMAS},
            {
                "reason": "no_usable_selected_identities"
                if rejected_selection_rows
                else "no_selected_push_laps",
                "selected_laps": len(selected),
                "laps": [],
            },
        )
    output_hashes, output_rows = {}, {}
    for name, schema in SCHEMAS.items():
        table = pa.Table.from_pylist(json_value(products[name]), schema=schema)
        output = folder / name
        with atomic_target(output) as temporary:
            pq.write_table(table, temporary)
        output_hashes[name], output_rows[name] = _sha(output.read_bytes()), table.num_rows
    summary.update(
        **provenance,
        input_fingerprint=fingerprint,
        generated_at=datetime.now(UTC).isoformat(),
        action="written",
        force=force,
        status="partial"
        if rejected_selection_rows
        or (laps and (source_limitations or any(lap_limitations.values())))
        else "success",
        output_sha256=output_hashes,
        output_rows=output_rows,
        source_limitations=source_limitations,
        rejected_selection_rows=rejected_selection_rows,
        laps=[
            {**identity, "limitations": lap_limitations[_lap_key(identity)]} for identity in laps
        ],
        audit=audit,
        methodology={
            "structure": "Complexos operacionais por consenso equilibrado entre pilotos",
            "inputs": "Somente push laps locais; fontes com hashes, versões e qualidade conferidos",
            "time": "SessionTime observado; sem interpolação, resampling ou Distance",
            "quality": "Auditoria car_quality persistida; dados insuficientes causam abstenção",
            "episodes": "Redução inicia abaixo do pleno; frenagem no primeiro Brake=True observado",
            "evidence": "separate exige pleno sustentado válido; join exige cobertura integral",
            "absence": "Sem retorno sustentado após censura ou trecho car inválido: insuficiente",
            "limits": "Passagens preservadas; não delimita regiões físicas nem tipos geométricos",
        },
    )
    write_json(summary, receipt, force=True)
    logger.info(
        "Corner complexes season=%s round=%s: %s %s",
        season,
        round_number,
        summary["status"],
        output_rows,
    )
    return summary
