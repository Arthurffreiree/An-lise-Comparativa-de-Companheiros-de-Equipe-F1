"""Integração offline da Etapa 7A: fontes da Etapa 6 conferidas, modelo, produto e recibo."""

import inspect
import json
import logging
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import sklearn

from f1_analysis.config.settings import Settings
from f1_analysis.ml.corner_categories.dataset import feature_frame, record_rows
from f1_analysis.ml.corner_categories.model import classify, evaluate
from f1_analysis.ml.corner_categories.parameters import (
    ALGORITHM_VERSION,
    SCHEMA_VERSION,
    CategoryParameters,
)
from f1_analysis.ml.corner_categories.schema import CATEGORY_SCHEMA, MODEL, OUTPUT
from f1_analysis.processing.complex_associations.pipeline import _implementation_current
from f1_analysis.processing.complex_regions.pipeline import _read, _sha
from f1_analysis.processing.corner_complexes import analysis as complexes
from f1_analysis.processing.driving_features import parameters as features
from f1_analysis.processing.driving_features.schema import FEATURE_SCHEMA
from f1_analysis.processing.driving_features.schema import OUTPUT as FEATURES_OUTPUT
from f1_analysis.utils.storage import atomic_target, json_value, read_json, write_json

logger = logging.getLogger(__name__)
STRUCTURE_COLUMNS = [
    "ComplexId",
    "RowType",
    "IdentificationStatus",
    "MarkerLabels",
    "FirstMarkerIndex",
]


def _round_number(path):
    return int(path.parts[-3].removeprefix("round="))


def _complexes_receipt(regions_receipt, root):
    """Recibo 5.3A exatamente como consumido pela 5.3B (hash conferido)."""
    reference = regions_receipt["source_inputs"]["corner_complexes"]
    provenance, content = _read(root / reference["path"], root)
    if content is None or provenance["sha256"] != reference["sha256"]:
        raise ValueError("Recibo 5.3A difere do consumido pela 5.3B")
    return provenance, json.loads(content)


def _missing_contribution(success, complexes_receipt, root, structures, frame):
    """Motivo comprovado de um round sem registros; None se o round contribui.

    no_circuit_markers: a 5.3A declara circuit_unavailable, o circuito bruto continua ausente
    e 5.3A e Etapa 6 estão vazias (a Etapa 6 fica partial). no_push_laps: Etapa 6 em success,
    5.3A sem voltas selecionadas e ambas vazias. Qualquer outro caso bloqueia o treino.
    """
    empty = not structures and not len(frame)
    if success and not empty:
        return None
    if success and empty and complexes_receipt.get("selected_laps") == 0:
        return "no_push_laps"
    circuit = complexes_receipt["circuit_input"]
    if (
        not success
        and empty
        and "circuit_unavailable" in complexes_receipt.get("source_limitations", [])
        and circuit.get("sha256") is None
        and not (root / circuit["path"]).exists()
    ):
        return "no_circuit_markers"
    raise ValueError(
        "Etapa 6 sem status success" if not success else "Round vazio sem motivo comprovado"
    )


def _load_round(folder, root):
    """Etapa 6 atual (recibo, saída, schema, implementação) e registros 5.3A pela cadeia.

    Status: available (contribui com registros), no_contribution (sem marcadores de circuito
    ou sem push laps, com motivo) ou unavailable_or_stale (bloqueia o treino).
    """
    provenance, content = _read(folder / "processing.json", root)
    provenance["round"] = _round_number(folder / "processing.json")
    try:
        if content is None:
            raise ValueError("Recibo da Etapa 6 ausente ou ilegível")
        receipt = json.loads(content)
        versions = receipt.get("algorithm_version"), receipt.get("schema_version")
        if versions != (features.ALGORITHM_VERSION, features.SCHEMA_VERSION):
            raise ValueError("Versões da Etapa 6 incompatíveis")
        _implementation_current(receipt["implementation_sha256"])
        data = (folder / FEATURES_OUTPUT).read_bytes()
        provenance["output_sha256"] = _sha(data)
        if receipt["output_sha256"].get(FEATURES_OUTPUT) != provenance["output_sha256"]:
            raise ValueError("Saída da Etapa 6 alterada após o recibo")
        table = pq.ParquetFile(BytesIO(data)).read()
        if not table.schema.equals(FEATURE_SCHEMA, check_metadata=False) or (
            table.schema.metadata != FEATURE_SCHEMA.metadata
        ):
            raise ValueError("Schema da Etapa 6 incompatível")
        # Registros estruturais: recibo 5.3B referido pela Etapa 6 → corner_complexes da 5.3A.
        regions_ref = receipt["source_inputs"]["complex_regions"]
        regions_provenance, regions_content = _read(root / regions_ref["path"], root)
        if regions_content is None or regions_provenance["sha256"] != regions_ref["sha256"]:
            raise ValueError("Recibo 5.3B difere do consumido pela Etapa 6")
        regions_receipt = json.loads(regions_content)
        expected = regions_receipt["source_inputs"]["corner_complexes"]["outputs"][
            "corner_complexes.parquet"
        ]
        structures_path = Path(regions_receipt["source_inputs"]["corner_complexes"]["path"])
        structures_path = root / structures_path.parent / "corner_complexes.parquet"
        structures_provenance, structures = _read(structures_path, root)
        if structures is None or structures_provenance["sha256"] != expected:
            raise ValueError("corner_complexes 5.3A difere do consumido pela 5.3B")
        parquet = pq.ParquetFile(BytesIO(structures))
        schema = complexes.SCHEMAS["corner_complexes.parquet"]
        if not parquet.schema_arrow.equals(schema, check_metadata=False):
            raise ValueError("Schema da 5.3A incompatível")
        provenance["complex_regions"] = regions_provenance
        provenance["corner_complexes"] = structures_provenance
        complexes_provenance, complexes_receipt = _complexes_receipt(regions_receipt, root)
        provenance["corner_complexes_receipt"] = complexes_provenance
        structures = parquet.read(columns=STRUCTURE_COLUMNS).to_pylist()
        frame = feature_frame(table)
        # Round sem registros só passa com motivo comprovado; entra no recibo e no fingerprint.
        missing = _missing_contribution(
            receipt.get("status") == "success", complexes_receipt, root, structures, frame
        )
        if missing:
            provenance.update(status="no_contribution", reason=missing)
            return provenance, None, None
        provenance["status"] = "available"
        return provenance, frame, structures
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as exc:
        provenance.update(status="unavailable_or_stale", reason=str(exc))
        return provenance, None, None


def _check_integrity(rows, structures_by_round, features_by_round, info, x):
    """Regras obrigatórias da etapa; violação indica defeito de implementação."""
    keys = Counter((r["Round"], r["ComplexId"]) for r in rows)
    expected = Counter(
        (round_number, s["ComplexId"])
        for round_number, structures in structures_by_round.items()
        for s in structures
    )
    if keys != expected or any(n > 1 for n in keys.values()):
        raise RuntimeError("Registros diferentes da estrutura 5.3A")
    for round_number, frame in features_by_round.items():
        known = {r["ComplexId"] for r in rows if r["Round"] == round_number}
        if not set(frame.ComplexId) <= known:
            raise RuntimeError("Passagem da Etapa 6 sem registro estrutural")
    classified = [r for r in rows if r["ClassificationStatus"] == "classified"]
    if info is not None and len(classified) != len(x):
        raise RuntimeError("Registros elegíveis sem classificação única")
    for row in rows:
        speed = row["RepresentativeAnchorSpeedKmh"]
        if speed is not None and not 0 < speed < 400:
            raise RuntimeError("Velocidade representativa fora do domínio")
        if (row["ClusterId"] is None) == (row["ClassificationStatus"] == "classified"):
            raise RuntimeError("Cluster atribuído fora de registro classificado")
    if info is not None:
        centroids = np.array(info["centroids_kmh"])
        if np.any(np.diff(centroids) <= 0):
            raise RuntimeError("Centroides não ordenados")
        for row in classified:
            nearest = int(np.abs(centroids - row["RepresentativeAnchorSpeedKmh"]).argmin())
            if nearest != row["SpeedRank"]:
                raise RuntimeError("Categoria diferente do centroide mais próximo")


def train_corner_categories(season, *, force=False, settings=None, parameters=None):
    settings, parameters = settings or Settings(), parameters or CategoryParameters()
    root = settings.project_root
    processed = settings.data_dir / "processed"
    folder = processed / "corner_categories" / f"season={season}" / "Q"
    receipt, output, model_path = folder / "processing.json", folder / OUTPUT, folder / MODEL
    summary = {"season": season, "session": "Q"}
    sources, features_by_round, structures_by_round = [], {}, {}
    pattern = f"season={season}/round=*/Q/processing.json"
    for path in sorted((processed / "driving_features").glob(pattern), key=_round_number):
        provenance, frame, structures = _load_round(path.parent, root)
        sources.append(provenance)
        if provenance["status"] == "available":
            features_by_round[provenance["round"]] = frame
            structures_by_round[provenance["round"]] = structures
    source_limitations = [
        f"round={s['round']}:unavailable_or_stale"
        for s in sources
        if s["status"] == "unavailable_or_stale"
    ]
    without_contribution = [
        {"round": s["round"], "reason": s["reason"]}
        for s in sources
        if s["status"] == "no_contribution"
    ]
    package_src = Path(inspect.getfile(Settings)).resolve().parents[2]
    implementation = {
        *Path(__file__).parent.glob("*.py"),
        Path(inspect.getfile(_implementation_current)),
        Path(inspect.getfile(_read)),
        Path(inspect.getfile(features)),
        Path(inspect.getfile(features)).with_name("schema.py"),
    }
    provenance = {
        "algorithm_version": ALGORITHM_VERSION,
        "schema_version": SCHEMA_VERSION,
        "parameters": asdict(parameters),
        "scaling": "none: K-Means unidimensional em km/h",
        "source_inputs": sources,
        "implementation_sha256": {
            "src/" + p.relative_to(package_src).as_posix(): _sha(p.read_bytes())
            for p in sorted(implementation)
        },
        "library_versions": {
            "scikit-learn": sklearn.__version__,
            "joblib": joblib.__version__,
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "pyarrow": pa.__version__,
        },
    }
    fingerprint = _sha(json.dumps(json_value(provenance), sort_keys=True).encode())
    if not force and receipt.is_file():
        try:
            previous = read_json(receipt)
            outputs = previous.get("output_sha256", {})
            if (
                previous.get("input_fingerprint") == fingerprint
                and previous.get("status") in ("success", "insufficient_data", "partial")
                and outputs
                and all(
                    (folder / name).is_file() and _sha((folder / name).read_bytes()) == digest
                    for name, digest in outputs.items()
                )
            ):
                logger.info("Corner categories season=%s: skipped", season)
                return {**previous, "action": "skipped"}
        except (OSError, ValueError, TypeError, AttributeError):
            logger.warning("Recibo ilegível; regenerando %s", folder)
    rows = []
    for round_number in sorted(structures_by_round):
        rows.extend(
            record_rows(
                season,
                round_number,
                structures_by_round[round_number],
                features_by_round[round_number],
                parameters,
            )
        )
    eligible = [r for r in rows if r["ClassificationStatus"] == "eligible"]
    x = np.array([r["RepresentativeAnchorSpeedKmh"] for r in eligible], dtype=float)
    evaluation, info, model = [], None, None
    if source_limitations:
        status, reason = "partial", "Fonte da Etapa 6 indisponível ou desatualizada; sem treino"
    elif len(x) <= parameters.n_clusters:
        status, reason = "insufficient_data", "Registros elegíveis insuficientes para o K-Means"
    else:
        models, evaluation = evaluate(x, parameters)
        model = models[parameters.n_clusters]
        info = classify(rows, model, x)
        status, reason = "success", None
    for row in rows:
        if row["ClassificationStatus"] == "eligible":
            row["ClassificationStatus"] = "not_trained"
    _check_integrity(rows, structures_by_round, features_by_round, info, x)
    table = pa.Table.from_pylist(json_value(rows), schema=CATEGORY_SCHEMA)
    with atomic_target(output) as temporary:
        pq.write_table(table, temporary)
    output_hashes = {OUTPUT: _sha(output.read_bytes())}
    if model is not None:
        with atomic_target(model_path) as temporary:
            joblib.dump(model, temporary)
        output_hashes[MODEL] = _sha(model_path.read_bytes())
    elif model_path.is_file():
        # Modelo antigo não corresponde a este recibo; o produto é desta própria etapa.
        model_path.unlink()
    classified = [r for r in rows if r["ClassificationStatus"] == "classified"]
    summary.update(
        **provenance,
        input_fingerprint=fingerprint,
        generated_at=datetime.now(UTC).isoformat(),
        action="written",
        force=force,
        status=status,
        reason=reason,
        output_sha256=output_hashes,
        output_rows={OUTPUT: table.num_rows},
        source_limitations=source_limitations,
        rounds_without_contribution=without_contribution,
        rounds={
            str(r): {
                "records": sum(row["Round"] == r for row in rows),
                "eligible": sum(
                    row["Round"] == r and row["ClassificationStatus"] == "classified"
                    for row in rows
                ),
            }
            for r in sorted(structures_by_round)
        },
        training={
            "unit": "registro estrutural da 5.3A (não passagens individuais)",
            "feature": "RepresentativeAnchorSpeedKmh (mediana das medianas por piloto)",
            "records": int(len(x)),
            "chosen_k": parameters.n_clusters if info else None,
            "evaluation": evaluation,
            "centroids_kmh": info["centroids_kmh"] if info else None,
            "boundaries_kmh": info["boundaries_kmh"] if info else None,
            "category_counts": dict(Counter(r["SpeedCategory"] for r in classified)),
            "category_by_row_type": {
                f"{row_type}/{category}": n
                for (row_type, category), n in sorted(
                    Counter((r["RowType"], r["SpeedCategory"]) for r in classified).items()
                )
            },
            "near_boundary": [
                {
                    "Round": r["Round"],
                    "ComplexId": r["ComplexId"],
                    "RepresentativeAnchorSpeedKmh": r["RepresentativeAnchorSpeedKmh"],
                    "BoundaryDistanceKmh": r["BoundaryDistanceKmh"],
                    "SpeedDispersionKmh": r["SpeedDispersionKmh"],
                }
                for r in classified
                if r["NearBoundary"]
            ],
            "insufficient_data": [
                {"Round": r["Round"], "ComplexId": r["ComplexId"]}
                for r in rows
                if r["ClassificationStatus"] == "insufficient_data"
            ],
        },
        methodology={
            "aggregation": "Mediana de AnchorSpeedKmh por piloto (mínimo de passagens por "
            "piloto), depois mediana das medianas; dispersão = IQR das medianas dos pilotos",
            "coverage": "Registro elegível com min_valid_passages e min_valid_drivers; senão "
            "insufficient_data, sem cluster",
            "rounds": "Todo round da temporada com recibo da Etapa 6 é conferido. Sem "
            "contribuição comprovada (no_circuit_markers: 5.3A com circuit_unavailable, circuito "
            "bruto ausente e cadeia vazia; no_push_laps: 5.3A sem voltas selecionadas), o round "
            "fica no recibo e no fingerprint sem registros; qualquer outra falha bloqueia o treino",
            "model": "KMeans 1D em km/h, sem scaler; k avaliados com inércia e silhouette; "
            "escolha por n_clusters (k=5: estabilidade dos limites e cobertura de intervenções "
            "para a 7B, com a distribuição contínua dos 17 circuitos)",
            "categories": "Nomes pela ordem dos centroides, depois do treino; ClusterId é o "
            "rótulo original do modelo",
            "near_boundary": "Distância ao limite mais próximo (ponto médio entre centroides) "
            "menor ou igual à dispersão entre pilotos",
            "scope": "Categorias operacionais de velocidade relativas aos circuitos usados; não "
            "são geometria, raio, downforce ou dificuldade",
        },
    )
    write_json(summary, receipt, force=True)
    logger.info(
        "Corner categories season=%s: %s records=%s classified=%s",
        season,
        status,
        table.num_rows,
        len(classified),
    )
    return summary
