"""Produto volta × marcador, com proveniência e qualidade separadas de falhas de execução."""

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
from f1_analysis.processing.corner_mapping.marker_matching import (
    ALGORITHM_VERSION,
    ANCHOR_SCHEMA,
    RAW_UNITS_PER_METER,
    SCHEMA_VERSION,
    MappingParameters,
    empty_rows,
    match_markers,
    prepare_markers,
)
from f1_analysis.processing.qualifying_laps import processed_qualifying_path
from f1_analysis.processing.telemetry.braking_events import IDENTITY_FIELDS
from f1_analysis.processing.telemetry.pipeline import (
    _read_telemetry,
    _selection_failure,
    _verify_identity,
)
from f1_analysis.processing.telemetry.position_matching import _coordinate
from f1_analysis.processing.telemetry.temporal_validation import _stream
from f1_analysis.utils.paths import SessionKey, circuit_path
from f1_analysis.utils.push_selection import _identity_keys, load_push_selection
from f1_analysis.utils.storage import atomic_target, json_value, read_json, write_json

logger = logging.getLogger(__name__)


def _distribution(values: list) -> dict:
    s = pd.Series(values, dtype=float).dropna()
    return {
        "count": len(s),
        "min": s.min(),
        "p25": s.quantile(0.25),
        "median": s.median(),
        "p75": s.quantile(0.75),
        "p95": s.quantile(0.95),
        "p99": s.quantile(0.99),
        "max": s.max(),
    }


def mapping_quality(rows: list[dict]) -> dict:
    by_lap, by_corner, by_driver = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in rows:
        by_lap[row["SelectionRow"]].append(row)
        by_corner[row["MarkerRowIndex"]].append(row)
        by_driver[row["Driver"] or row["DriverNumber"] or "UNKNOWN"].append(row)
    inversions = ties = shared = 0
    for lap in by_lap.values():
        anchors = sorted(
            (r for r in lap if r.get("PositionRawRowIndex") is not None),
            key=lambda r: r["CornerOrder"],
        )
        counts = Counter(r["PositionRawRowIndex"] for r in anchors)
        shared += sum(counts[r["PositionRawRowIndex"]] > 1 for r in anchors)
        for a, b in zip(anchors, anchors[1:], strict=False):
            delta = b["PositionSessionTimeSeconds"] - a["PositionSessionTimeSeconds"]
            inversions += delta < 0
            ties += delta == 0
    return {
        "rows": len(rows),
        "status_counts": dict(Counter(r["MappingStatus"] for r in rows)),
        "assigned_rows": sum(r.get("PositionRawRowIndex") is not None for r in rows),
        "limitation_counts": dict(Counter(flag for r in rows for flag in r["MappingLimitations"])),
        "ordered_inversions": inversions,
        "ordered_ties": ties,
        "shared_anchor_rows": shared,
        "distance_meters": _distribution([r.get("MarkerDistanceMeters") for r in rows]),
        "anchor_max_gap_ms": _distribution([r.get("AnchorMaxGapMs") for r in rows]),
        "by_corner": [
            {
                "marker_row_index": index,
                "corner_number": group[0]["CornerNumber"],
                "corner_letter": group[0]["CornerLetter"],
                "status_counts": dict(Counter(r["MappingStatus"] for r in group)),
                "distance_meters": _distribution([r.get("MarkerDistanceMeters") for r in group]),
            }
            for index, group in sorted(by_corner.items())
        ],
        "by_driver": {
            driver: {
                "laps": len({r["SelectionRow"] for r in group}),
                "expected_rows": len(group),
                "status_counts": dict(Counter(r["MappingStatus"] for r in group)),
            }
            for driver, group in sorted(by_driver.items())
        },
    }


def map_corner_anchors(
    season: int,
    round_number: int,
    *,
    force: bool = False,
    settings: Settings | None = None,
    parameters: MappingParameters | None = None,
) -> dict:
    if season < 2020:
        raise ValueError("Escala X/Y desta etapa validada apenas para temporadas >= 2020")
    settings, parameters = settings or Settings(), parameters or MappingParameters()
    key = SessionKey(season, round_number, "Q")
    selection = processed_qualifying_path(key, settings)
    circuit_source = circuit_path(key, settings)
    folder = settings.data_dir / "processed" / "corner_mapping" / key.partition / "Q"
    output, receipt = folder / "corner_anchors.parquet", folder / "processing.json"
    summary = {"season": season, "round": round_number, "session": "Q", "failures": []}
    selected = load_push_selection(selection, key, summary, _selection_failure)
    circuit_content = circuit_source.read_bytes()
    markers, marker_audit = prepare_markers(pd.read_parquet(BytesIO(circuit_content)))
    inputs, contents = [], {}
    for item in selected:
        if not item["errors"]:
            record, content = _read_telemetry(item, key, settings)
            inputs.append(record)
            contents[item["selection_row"]] = content
    sources = {
        Path(__file__),
        Path(inspect.getfile(match_markers)),
        *(
            Path(inspect.getfile(f))
            for f in (load_push_selection, _verify_identity, _stream, _coordinate)
        ),
    }
    provenance = {
        "algorithm_version": ALGORITHM_VERSION,
        "schema_version": SCHEMA_VERSION,
        "implementation_sha256": {
            "/".join(path.parts[-3:]): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(sources)
        },
        "library_versions": {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "pyarrow": pa.__version__,
        },
        "parameters": asdict(parameters),
        "raw_units_per_meter": RAW_UNITS_PER_METER,
        "selection_path": selection.relative_to(settings.project_root).as_posix(),
        "selection_sha256": summary["selection_sha256"],
        "circuit_path": circuit_source.relative_to(settings.project_root).as_posix(),
        "circuit_sha256": hashlib.sha256(circuit_content).hexdigest(),
        "telemetry_inputs": inputs,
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
                logger.info("Corner mapping season=%s round=%s: skipped", season, round_number)
                return {**previous, "action": "skipped"}
        except (OSError, ValueError, AttributeError):
            logger.warning("Auditoria anterior ilegível; regenerando %s", folder)
    prepared, audits = [], []
    for item in selected:
        identity = {field: item[field] for field in IDENTITY_FIELDS}
        audit = {**identity, "selection_row": item["selection_row"], "errors": list(item["errors"])}
        audits.append(audit)
        data = None
        if not item["errors"]:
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
        for identity, data, audit in prepared
        if not audit["errors"]
        for k in _identity_keys(identity)
    )
    rows = []
    for identity, data, audit in prepared:
        if not audit["errors"] and any(identities[k] > 1 for k in _identity_keys(identity)):
            audit["errors"].append("duplicate_resolved_identity")
        matched = empty_rows(markers, "input_failure")
        if not audit["errors"]:
            try:
                matched, position_audit = match_markers(data, markers, parameters)
                audit["positions"] = position_audit
            except Exception as exc:
                audit["errors"].append(f"{type(exc).__name__}: {exc}")
                logger.exception(
                    "Falha de mapeamento %s lap %s", identity["Driver"], identity["LapNumber"]
                )
        for row in matched:
            row.update(identity, SelectionRow=audit["selection_row"])
        audit.update(
            status="failed" if audit["errors"] else "success",
            mapping_status_counts=dict(Counter(r["MappingStatus"] for r in matched)),
        )
        rows.extend(matched)
    quality = mapping_quality(rows)
    if quality["ordered_inversions"]:
        raise RuntimeError("Invariante violada: associação final inverteu SessionTime")
    table = pa.Table.from_pylist(json_value(rows), schema=ANCHOR_SCHEMA)
    failed = sum(bool(a["errors"]) for a in audits)
    summary.update(
        **provenance,
        input_fingerprint=fingerprint,
        generated_at=datetime.now(UTC).isoformat(),
        action="written",
        force=force,
        status="failed" if audits and failed == len(audits) else "partial" if failed else "success",
        marker_audit=marker_audit,
        marker_count=len(markers),
        expected_rows=len(selected) * len(markers),
        output_rows=table.num_rows,
        laps=audits,
        quality=quality,
        methodology={
            "order": "Number/Letter crescentes; índice pos e SessionTime não decrescentes",
            "objective": "Máxima cobertura, mínima soma geométrica, desempate pelos índices",
            "candidates": "K mais próximos até d_min + candidate_band_meters; sem expansão",
            "ambiguity": "Mesma cobertura e custo total até ótimo + ambiguity_delta_meters",
            "distance_warning": "Aviso operacional: ambiguous; sem garantir precisão física",
            "neighbors": "Pos adjacentes inclusive inválidas; não delimitam passagem exata",
            "time": "SessionTime canônico; Time relativo à volta; segundos; gaps em milissegundos",
            "units_source": "FastF1 3.9.2: core.Telemetry/_api.position_data; 1/10 m desde 2020",
        },
    )
    with atomic_target(output) as temporary:
        pq.write_table(table, temporary)
    summary["output_sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
    write_json(summary, receipt, force=True)
    logger.info(
        "Corner mapping season=%s round=%s status=%s laps=%s rows=%s mapping=%s",
        season,
        round_number,
        summary["status"],
        len(selected),
        len(rows),
        quality["status_counts"],
    )
    return json_value(summary)
