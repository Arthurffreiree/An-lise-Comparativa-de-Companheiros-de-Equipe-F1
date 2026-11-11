"""Processamento local de Speed com contexto opcional e recibo reproduzível."""

import hashlib
import inspect
import json
import logging
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from f1_analysis.config.settings import Settings
from f1_analysis.processing.qualifying_laps import processed_qualifying_path
from f1_analysis.processing.speed_minima.context import add_context, load_context_source
from f1_analysis.processing.speed_minima.detection import (
    ALGORITHM_VERSION,
    MINIMUM_SCHEMA,
    SCHEMA_VERSION,
    MinimumParameters,
    car_quality_parameters,
    detect_minima,
)
from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.car_quality import assess_car_quality
from f1_analysis.processing.telemetry.pipeline import (
    _read_telemetry,
    _selection_failure,
    _verify_identity,
)
from f1_analysis.processing.telemetry.position_matching import match_positions
from f1_analysis.processing.telemetry.temporal_validation import validate_streams
from f1_analysis.utils.paths import SessionKey
from f1_analysis.utils.push_selection import _identity_keys, load_push_selection
from f1_analysis.utils.storage import atomic_target, json_value, read_json, write_json

logger = logging.getLogger(__name__)


def quality_counts(rows):
    return {
        "rows": len(rows),
        "class_counts": dict(Counter(r["ProminenceClass"] or "unclassified" for r in rows)),
        "status_counts": dict(Counter(r["MinimumStatus"] for r in rows)),
        "position_status_counts": dict(Counter(r["PositionWindowStatus"] for r in rows)),
        "anchor_context_counts": dict(Counter(r["AnchorContextStatus"] for r in rows)),
        "event_context_counts": dict(Counter(r["EventContextStatus"] for r in rows)),
        "limitation_counts": {
            field: dict(Counter(flag for r in rows for flag in r[field]))
            for field in (
                "MinimumLimitations",
                "PositionLimitations",
                "AnchorContextLimitations",
                "EventContextLimitations",
            )
        },
    }


def process_speed_minima(season, round_number, *, force=False, settings=None, parameters=None):
    settings, parameters = settings or Settings(), parameters or MinimumParameters()
    key = SessionKey(season, round_number, "Q")
    selection = processed_qualifying_path(key, settings)
    folder = settings.data_dir / "processed" / "speed_minima" / key.partition / "Q"
    output, receipt = folder / "speed_minima.parquet", folder / "processing.json"
    summary = {"season": season, "round": round_number, "session": "Q", "failures": []}
    selected = load_push_selection(selection, key, summary, _selection_failure)
    inputs, contents = [], {}
    for item in selected:
        if not item["errors"]:
            record, content = _read_telemetry(item, key, settings)
            inputs.append(record)
            contents[item["selection_row"]] = content
    context_provenance, sources = {}, {}
    # Eventos só servem de contexto se marcados com a mesma regra de qualidade car.
    quality_reference = {
        "parameters": asdict(car_quality_parameters(parameters)),
        "implementation_sha256": hashlib.sha256(
            Path(inspect.getfile(assess_car_quality)).read_bytes()
        ).hexdigest(),
    }
    for kind, directory, filename, receipt_name, versions in (
        ("anchors", "corner_mapping", "corner_anchors.parquet", "processing.json", ("1", "1")),
        ("braking", "events", "braking_events.parquet", "processing.json", ("3", "2")),
        ("throttle", "events", "throttle_events.parquet", "throttle_processing.json", ("2", "1")),
    ):
        base = settings.data_dir / "processed" / directory / key.partition / "Q"
        context_provenance[kind], sources[kind] = load_context_source(
            base / filename,
            base / receipt_name,
            summary["selection_sha256"],
            inputs,
            versions,
            settings.project_root,
            kind,
            None if kind == "anchors" else quality_reference,
        )
    implementation = {
        Path(__file__),
        *(
            Path(inspect.getfile(f))
            for f in (
                detect_minima,
                assess_car_quality,
                add_context,
                match_positions,
                validate_streams,
                _verify_identity,
                load_push_selection,
            )
        ),
    }
    provenance = {
        "algorithm_version": ALGORITHM_VERSION,
        "schema_version": SCHEMA_VERSION,
        "parameters": asdict(parameters),
        "implementation_sha256": {
            "/".join(p.parts[-3:]): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(implementation)
        },
        "library_versions": {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "pyarrow": pa.__version__,
        },
        "selection_path": selection.relative_to(settings.project_root).as_posix(),
        "selection_sha256": summary["selection_sha256"],
        "telemetry_inputs": inputs,
        "context_inputs": context_provenance,
    }
    fingerprint = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
    if not force and output.is_file() and receipt.is_file():
        try:
            previous = read_json(receipt)
            if (
                previous.get("input_fingerprint") == fingerprint
                and previous.get("status") == "success"
                and previous.get("output_sha256") == hashlib.sha256(output.read_bytes()).hexdigest()
            ):
                logger.info("Speed minima season=%s round=%s: skipped", season, round_number)
                return {**previous, "action": "skipped"}
        except (OSError, ValueError, AttributeError):
            logger.warning("Recibo ilegível; regenerando %s", folder)
    prepared, audits = [], []
    for item in selected:
        identity = {field: item[field] for field in IDENTITY_FIELDS}
        audit = {**identity, "selection_row": item["selection_row"], "errors": list(item["errors"])}
        audits.append(audit)
        data = None
        if not audit["errors"]:
            try:
                content = contents[item["selection_row"]]
                if content is None:
                    raise ValueError("Telemetria ausente, ilegível ou com aliases ambíguos")
                data = pd.read_parquet(BytesIO(content))
                identity = _verify_identity(data, item)
                audit.update(identity)
            except Exception as exc:
                audit["errors"].append(f"{type(exc).__name__}: {exc}")
        prepared.append((identity, data, audit))
    identities = Counter(
        k
        for identity, _, audit in prepared
        if not audit["errors"]
        for k in _identity_keys(identity)
    )
    rows = []
    for identity, data, audit in prepared:
        if not audit["errors"] and any(identities[k] > 1 for k in _identity_keys(identity)):
            audit["errors"].append("duplicate_resolved_identity")
        minima = []
        if not audit["errors"]:
            try:
                minima, car, validation = detect_minima(data, parameters)
                audit["validation"] = validation
                audit["context"] = add_context(
                    minima, car, identity, sources, validation, parameters
                )
                for row in minima:
                    row.update(identity)
            except Exception as exc:
                minima = []
                audit["errors"].append(f"{type(exc).__name__}: {exc}")
                logger.exception(
                    "Falha nos mínimos de %s lap %s", identity["Driver"], identity["LapNumber"]
                )
        audit.update(
            status="failed" if audit["errors"] else "success", quality=quality_counts(minima)
        )
        rows.extend(minima)
    table = pa.Table.from_pylist(json_value(rows), schema=MINIMUM_SCHEMA)
    failed = sum(bool(a["errors"]) for a in audits)
    summary.update(
        **provenance,
        input_fingerprint=fingerprint,
        generated_at=datetime.now(UTC).isoformat(),
        action="written",
        force=force,
        status="failed" if audits and failed == len(audits) else "partial" if failed else "success",
        output_rows=table.num_rows,
        laps=audits,
        quality=quality_counts(rows),
        methodology={
            "detector": "Speed original; platô com vizinhos maiores; sem suavização",
            "edges": "Borda só com vizinha maior; platô único sem vizinhas não gera candidato",
            "prominence": "Máximos até valor menor ou borda; mínimo das amplitudes laterais",
            "window": "Car anterior/posterior; platô preservado sem instante central",
            "time": "SessionTime canônico; Time da volta descritivo; índices raw originais",
            "positions": "Matcher compartilhado; before/inside/after; sem distância persistida",
            "context": "Todos os IDs compatíveis; [] ausência; null indisponível/stale",
            "quality": "Trechos invalid excluídos; saltos separam segmentos, preservando ambas",
            "confirmation": "Incomplete se o lado limitado por defeito não alcança o limiar",
            "status": "complete | incomplete; sem suspect",
            "thresholds": "Critérios operacionais de Monza 2026; configuráveis; reavaliar",
            "event_quality": "Detecção 4.1/4.2 inalterada; apenas tokens de qualidade",
            "event_context": "Partial: evento ligado com fallback ou eventos sem intervalo",
            "context_quality": "Eventos exigem mesmos parâmetros/implementação de qualidade car",
        },
    )
    with atomic_target(output) as temporary:
        pq.write_table(table, temporary)
    summary["output_sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
    write_json(summary, receipt, force=True)
    logger.info(
        "Speed minima season=%s round=%s status=%s laps=%s rows=%s classes=%s",
        season,
        round_number,
        summary["status"],
        len(selected),
        len(rows),
        summary["quality"]["class_counts"],
    )
    return json_value(summary)
