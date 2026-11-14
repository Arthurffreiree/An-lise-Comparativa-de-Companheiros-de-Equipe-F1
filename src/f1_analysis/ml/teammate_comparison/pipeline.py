"""Integração offline da Etapa 7B: fontes conferidas pela 7A, análises, produtos e recibo."""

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
from f1_analysis.ml.corner_categories import parameters as categories_version
from f1_analysis.ml.corner_categories.schema import CATEGORY_SCHEMA
from f1_analysis.ml.corner_categories.schema import OUTPUT as CATEGORY_OUTPUT
from f1_analysis.ml.teammate_comparison.analysis import (
    anova_r2,
    category_heterogeneity,
    category_transfer,
    classify_pair,
    holm,
    paired_difference,
    rng_for,
    split_half,
)
from f1_analysis.ml.teammate_comparison.dataset import (
    KEY,
    STAGE6_COLUMNS,
    global_deviations,
    observations,
    pair_observations,
    paired_frame,
    teammate_pairs,
    valid_passages,
)
from f1_analysis.ml.teammate_comparison.parameters import (
    ALGORITHM_VERSION,
    DESCRIPTIVE_FEATURES,
    FEATURES,
    MODEL_FEATURES,
    SCHEMA_VERSION,
    SCOPES,
    ComparisonParameters,
)
from f1_analysis.ml.teammate_comparison.schema import (
    BRAKE_LIFT,
    CLASSIFIER,
    DIFFERENCES,
    HETEROGENEITY,
    OBSERVATIONS,
    ROBUSTNESS,
    SCHEMAS,
    TRANSFER,
)
from f1_analysis.ml.teammate_comparison.uncertainty import (
    DETERMINISTIC,
    bound_passages,
    extreme_passages,
    pair_data,
    uniform_draws,
)
from f1_analysis.processing.complex_associations.pipeline import _implementation_current
from f1_analysis.processing.complex_regions.pipeline import _read, _sha
from f1_analysis.processing.driving_features import schema as features_schema
from f1_analysis.utils.storage import atomic_target, json_value, read_json, write_json

logger = logging.getLogger(__name__)
PAIR_COLUMNS = ["PairId", "Team", "DriverA", "DriverB"]
SUMMARY_KEYS = ("PairId", "Records", "Rounds", "Auc", "NullAucP95", "PValue", "PValueHolm")


def _load_sources(season, root, processed):
    """Recibo e produto da 7A atuais e as saídas da Etapa 6 exatamente como a 7A as consumiu."""
    folder = processed / "corner_categories" / f"season={season}" / "Q"
    provenance, content = _read(folder / "processing.json", root)
    if content is None:
        raise ValueError("Recibo da 7A ausente ou ilegível")
    receipt = json.loads(content)
    if receipt.get("status") != "success":
        raise ValueError("7A sem status success")
    versions = receipt.get("algorithm_version"), receipt.get("schema_version")
    if versions != (categories_version.ALGORITHM_VERSION, categories_version.SCHEMA_VERSION):
        raise ValueError("Versões da 7A incompatíveis")
    _implementation_current(receipt["implementation_sha256"])
    output, data = _read(folder / CATEGORY_OUTPUT, root)
    if data is None or output["sha256"] != receipt["output_sha256"].get(CATEGORY_OUTPUT):
        raise ValueError("Saída da 7A alterada após o recibo")
    table = pq.ParquetFile(BytesIO(data)).read()
    if not table.schema.equals(CATEGORY_SCHEMA, check_metadata=False) or (
        table.schema.metadata != CATEGORY_SCHEMA.metadata
    ):
        raise ValueError("Schema da 7A incompatível")
    categories = table.select(["Round", "ComplexId", "SpeedCategory", "ClassificationStatus"])
    rounds, frames = [], []
    for source in receipt["source_inputs"]:
        entry = {"round": source["round"], "status": source["status"]}
        if source["status"] != "available":
            rounds.append({**entry, "reason": source.get("reason")})
            continue
        stage6, _ = _read(root / source["path"], root)
        if stage6["sha256"] != source["sha256"]:
            raise ValueError(f"Recibo da Etapa 6 difere do consumido pela 7A: {source['path']}")
        path = (root / source["path"]).parent / features_schema.OUTPUT
        out, data = _read(path, root)
        if data is None or out["sha256"] != source["output_sha256"]:
            raise ValueError(f"Saída da Etapa 6 difere da consumida pela 7A: {out['path']}")
        frames.append(pq.ParquetFile(BytesIO(data)).read(columns=STAGE6_COLUMNS).to_pandas())
        rounds.append({**entry, "receipt": stage6, "output": out})
    sources = {"corner_categories": {**provenance, "output": output}, "driving_features": rounds}
    return sources, categories.to_pandas(), pd.concat(frames, ignore_index=True)


def _brake_lift(passages, pairs, params):
    """Taxa de freio entre as passagens com intervenção e BrakeObserved conhecido (C)."""
    known = passages.loc[
        passages.SpeedCategory.notna()
        & passages.InterventionStatus.eq("observed")
        & passages.BrakeObserved.notna()
    ].assign(Brake=lambda f: f.BrakeObserved.astype(bool))
    columns = ["Season", "Session", "Round", "ComplexId", "SpeedCategory", "Driver"]
    grouped = known.groupby(columns).Brake
    rates = pd.concat([grouped.size().rename("Passages"), grouped.sum().rename("Brakes")], axis=1)
    rates = rates.loc[rates.Passages >= params.brake_rate_min_passages].reset_index()
    rows = []
    for (pair_id, team, a, b), rounds in pairs.items():
        in_rounds = rates.loc[rates.Round.isin(rounds)]
        merged = in_rounds.loc[in_rounds.Driver.eq(a)].merge(
            in_rounds.loc[in_rounds.Driver.eq(b)],
            on=["Season", "Session", *KEY, "SpeedCategory"],
            suffixes=("A", "B"),
        )
        for row in merged.itertuples(index=False):
            rate_a, rate_b = row.BrakesA / row.PassagesA, row.BrakesB / row.PassagesB
            rows.append(
                {
                    "PairId": pair_id,
                    "Team": team,
                    "DriverA": a,
                    "DriverB": b,
                    "Season": row.Season,
                    "Round": row.Round,
                    "Session": row.Session,
                    "ComplexId": row.ComplexId,
                    "SpeedCategory": row.SpeedCategory,
                    "InterventionPassagesA": row.PassagesA,
                    "InterventionPassagesB": row.PassagesB,
                    "BrakePassagesA": row.BrakesA,
                    "BrakePassagesB": row.BrakesB,
                    "BrakeRateA": rate_a,
                    "BrakeRateB": rate_b,
                    "BrakeRateDifference": rate_a - rate_b,
                    "Highlight": abs(rate_a - rate_b) >= params.brake_rate_highlight,
                }
            )
    return rows


def _context(obs, params):
    """Equipe × piloto (R² de ANOVA) e persistência do sinal entre rounds pares e ímpares (D)."""
    deviations = global_deviations(obs, params)
    return {
        "observations": len(deviations),
        "anova_r2": {
            feature: {
                "team": anova_r2(deviations, feature, "Team"),
                "driver": anova_r2(deviations, feature, "Driver"),
            }
            for feature in MODEL_FEATURES
        },
        "split_half": {
            feature: split_half(deviations, feature, min_observations=20)
            for feature in MODEL_FEATURES
        },
    }


def _eligible_categories(categories, params):
    counts = pd.Series(categories).value_counts()
    return [c for c in params.categories if counts.get(c, 0) >= params.min_category_records]


def _heterogeneity(identity, paired, params):
    """F1 por feature do modelo: a diferença A − B muda entre categorias de velocidade?"""
    categories = paired.SpeedCategory.to_numpy(dtype=object)
    eligible = _eligible_categories(categories, params)
    selected = paired.loc[paired.SpeedCategory.isin(eligible)]
    counts = {"Records": len(selected), "Rounds": int(selected.Round.nunique())}
    rows = []
    for feature in MODEL_FEATURES:
        base = {**identity, "Feature": feature, "Categories": eligible, **counts}
        if len(eligible) < 2:
            rows.append({**base, "Status": "insufficient_data"})
            continue
        values = (paired[f"{feature}_A"] - paired[f"{feature}_B"]).to_numpy(dtype=float)
        rng = rng_for(params, identity["Scope"], identity["PairId"], "heterogeneity", feature)
        result = category_heterogeneity(
            values, paired.Round.to_numpy(), categories, eligible, params, rng
        )
        rows.append(base | result)
    return rows


def _transfer(identity, rows, params, n_jobs):
    """F2 por categoria: AUC com todas as categorias no treino e sem a categoria testada."""
    x = rows[[f"{f}Relative" for f in MODEL_FEATURES]].to_numpy(dtype=float)
    y = rows.Role.eq("A").astype(int).to_numpy()
    groups = rows.Round.to_numpy()
    categories = rows.SpeedCategory.to_numpy(dtype=object)
    records = rows.loc[rows.Role.eq("A")]
    output = []
    for category in params.categories:
        target = categories == category
        counts = {
            "Records": int(target.sum() // 2),
            "Rounds": int(records.loc[records.SpeedCategory.eq(category)].Round.nunique()),
        }
        base = {**identity, "Category": category, **counts}
        if (
            counts["Records"] < params.min_category_records
            or (~target).sum() // 2 < params.min_category_records
            or counts["Rounds"] < 2
        ):
            output.append({**base, "Status": "insufficient_data"})
            continue
        rng = rng_for(params, identity["Scope"], identity["PairId"], "transfer", category)
        output.append(base | category_transfer(x, y, groups, target, params, rng, n_jobs))
    return output


def _apply_holm(rows, column, target):
    tested = [r for r in rows if r["Status"] == "success"]
    for row, adjusted in zip(tested, holm([r[column] for r in tested]), strict=True):
        row[target] = float(adjusted)


def _robustness(passages, pair_rounds, coverage, diff_rows, clf_rows, params, n_jobs):
    """G: diferenças pareadas e classificador com outros valores dentro dos intervalos."""
    valid = valid_passages(passages, params, "all")
    main = {
        c["PairId"]: (c["Records"], c["Rounds"])
        for c in coverage
        if c["Scope"] == "all" and c["Analyzed"]
    }
    pairs, identities = {}, {}
    for (pair_id, team, a, b), rounds in pair_rounds.items():
        if pair_id in main:
            pairs[pair_id] = (rounds, a, b)
            identities[pair_id] = {
                "Scope": "all",
                "PairId": pair_id,
                "Team": team,
                "DriverA": a,
                "DriverB": b,
            }
    midpoint = {
        (r["PairId"], r["Feature"]): r["MedianDifference"]
        for r in diff_rows
        if r["Scope"] == "all" and r["Category"] == "all" and r["Feature"] in MODEL_FEATURES
    }
    null_p95 = {
        r["PairId"]: r["NullAucP95"]
        for r in clf_rows
        if r["Scope"] == "all" and r["Status"] == "success"
    }
    bounds = {
        s: observations(bound_passages(valid, i), params) for i, s in enumerate(DETERMINISTIC[:2])
    }
    rows = []
    for pair_id, (rounds, a, b) in pairs.items():
        signs = {f: float(np.sign(midpoint[(pair_id, f)])) for f in MODEL_FEATURES}
        sources = {
            **bounds,
            **{
                s: observations(extreme_passages(valid, a, b, s), params) for s in DETERMINISTIC[2:]
            },
        }
        for scenario in DETERMINISTIC:
            paired, _, _, _ = pair_data(sources[scenario], rounds, a, b, params)
            base = {**identities[pair_id], "Scenario": scenario}
            for feature in MODEL_FEATURES:
                values = (paired[f"{feature}_A"] - paired[f"{feature}_B"]).to_numpy(dtype=float)
                rng = rng_for(params, "bracket", scenario, pair_id, feature)
                result = paired_difference(
                    values, paired.Round.to_numpy(), params, rng, params.min_common_records
                )
                estimate = result.get("MedianDifference")
                rows.append(
                    {
                        **base,
                        "Target": feature,
                        "Records": result["Records"],
                        "Rounds": result["Rounds"],
                        "Estimate": estimate,
                        "CiLow": result.get("CiLow"),
                        "CiHigh": result.get("CiHigh"),
                        "SameSignShare": None
                        if estimate is None
                        else float(np.sign(estimate) == signs[feature]),
                        "Status": result["Status"],
                    }
                )
    draws = uniform_draws(valid, pairs, params, rng_for(params, "bracket", "uniform"), n_jobs)
    for pair_id in pairs:
        records, n_rounds = main[pair_id]
        base = {
            **identities[pair_id],
            "Scenario": "uniform",
            "Records": records,
            "Rounds": n_rounds,
            "Status": "success",
        }
        medians = np.array([draw[pair_id][0] for draw in draws])
        aucs = np.array([draw[pair_id][1] for draw in draws])
        for i, feature in enumerate(MODEL_FEATURES):
            sign = np.sign(midpoint[(pair_id, feature)])
            rows.append(
                {
                    **base,
                    "Target": feature,
                    "Estimate": float(np.median(medians[:, i])),
                    "DrawLow": float(np.quantile(medians[:, i], 0.025)),
                    "DrawHigh": float(np.quantile(medians[:, i], 0.975)),
                    "SameSignShare": float(np.mean(np.sign(medians[:, i]) == sign)),
                }
            )
        rows.append(
            {
                **base,
                "Target": "classifier",
                "Estimate": float(np.median(aucs)),
                "DrawLow": float(np.quantile(aucs, 0.025)),
                "DrawHigh": float(np.quantile(aucs, 0.975)),
                "NullAucP95": null_p95[pair_id],
                "AboveNullShare": float(np.mean(aucs > null_p95[pair_id])),
            }
        )
    return rows


def _analyze(passages, params, n_jobs):
    pairs = teammate_pairs(passages)
    pair_rounds = pairs.groupby(PAIR_COLUMNS).Round.apply(lambda r: sorted(set(r)))
    obs_rows, diff_rows, clf_rows, coverage, context = [], [], [], [], None
    heterogeneity_rows, transfer_rows = [], []
    for scope in SCOPES:
        obs = observations(valid_passages(passages, params, scope), params)
        if scope == "all":
            context = _context(obs, params)
        scope_classifier = []
        for (pair_id, team, a, b), rounds in pair_rounds.items():
            identity = {"Scope": scope, "PairId": pair_id, "Team": team, "DriverA": a, "DriverB": b}
            rows = pair_observations(obs, rounds, a, b, params)
            paired = paired_frame(rows) if len(rows) else pd.DataFrame(columns=[*KEY])
            counts = {"Records": len(paired), "Rounds": int(paired.Round.nunique())}
            analyzed = (
                counts["Records"] >= params.min_common_records
                and counts["Rounds"] >= params.min_common_rounds
            )
            coverage.append(
                {**identity, "RoundsTogether": len(rounds), **counts, "Analyzed": analyzed}
            )
            if not analyzed:
                scope_classifier.append(
                    {**identity, **counts, "Observations": len(rows), "Status": "insufficient_data"}
                )
                continue
            obs_rows.extend({**identity, **row} for row in rows.to_dict("records"))
            for category in ("all", *params.categories):
                sub = paired if category == "all" else paired.loc[paired.SpeedCategory.eq(category)]
                minimum = (
                    params.min_common_records if category == "all" else params.min_category_records
                )
                for feature in FEATURES:
                    values = (sub[f"{feature}_A"] - sub[f"{feature}_B"]).to_numpy(dtype=float)
                    rng = rng_for(params, scope, pair_id, category, feature)
                    result = paired_difference(values, sub.Round.to_numpy(), params, rng, minimum)
                    role = "model" if feature in MODEL_FEATURES else "descriptive"
                    diff_rows.append(
                        {**identity, "Category": category, "Feature": feature, "FeatureRole": role}
                        | result
                    )
            x = rows[[f"{f}Relative" for f in MODEL_FEATURES]].to_numpy(dtype=float)
            y = rows.Role.eq("A").astype(int).to_numpy()
            rng = rng_for(params, scope, pair_id, "classifier")
            result = classify_pair(x, y, rows.Round.to_numpy(), params, rng, n_jobs)
            scope_classifier.append({**identity, **counts, "Observations": len(rows), **result})
            if scope == "all":
                # Dependência da categoria da 7A só no escopo principal (F1 e F2).
                heterogeneity_rows.extend(_heterogeneity(identity, paired, params))
                transfer_rows.extend(_transfer(identity, rows, params, n_jobs))
        _apply_holm(scope_classifier, "PValue", "PValueHolm")
        clf_rows.extend(scope_classifier)
    # Holm em cada família: F1 entre pares × features; F2 entre pares × categorias.
    _apply_holm(heterogeneity_rows, "PValue", "PValueHolm")
    _apply_holm(transfer_rows, "PValueAll", "PValueAllHolm")
    _apply_holm(transfer_rows, "PValueWithout", "PValueWithoutHolm")
    robustness = _robustness(passages, pair_rounds, coverage, diff_rows, clf_rows, params, n_jobs)
    tables = {
        OBSERVATIONS: obs_rows,
        DIFFERENCES: diff_rows,
        CLASSIFIER: clf_rows,
        BRAKE_LIFT: _brake_lift(passages, pair_rounds, params),
        HETEROGENEITY: heterogeneity_rows,
        TRANSFER: transfer_rows,
        ROBUSTNESS: robustness,
    }
    return tables, coverage, context


def compare_teammates(season, *, force=False, settings=None, parameters=None, n_jobs=-1):
    settings, parameters = settings or Settings(), parameters or ComparisonParameters()
    root = settings.project_root
    processed = settings.data_dir / "processed"
    folder = processed / "teammate_comparison" / f"season={season}" / "Q"
    receipt = folder / "processing.json"
    try:
        sources, categories, passages = _load_sources(season, root, processed)
        source_error = None
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as exc:
        sources, categories, passages, source_error = {"error": str(exc)}, None, None, str(exc)
    package_src = Path(inspect.getfile(Settings)).resolve().parents[2]
    implementation = {
        *Path(__file__).parent.glob("*.py"),
        Path(inspect.getfile(categories_version)),
        Path(inspect.getfile(categories_version)).with_name("schema.py"),
        Path(inspect.getfile(features_schema)),
        Path(inspect.getfile(_implementation_current)),
        Path(inspect.getfile(_read)),
    }
    provenance = {
        "algorithm_version": ALGORITHM_VERSION,
        "schema_version": SCHEMA_VERSION,
        "parameters": asdict(parameters),
        "scopes": list(SCOPES),
        "features": {"model": list(MODEL_FEATURES), "descriptive": list(DESCRIPTIVE_FEATURES)},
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
                logger.info("Teammate comparison season=%s: skipped", season)
                return {**previous, "action": "skipped"}
        except (OSError, ValueError, TypeError, AttributeError):
            logger.warning("Recibo ilegível; regenerando %s", folder)
    if source_error:
        status, reason = "partial", f"Fonte indisponível ou desatualizada: {source_error}"
        tables, coverage, context = {name: [] for name in SCHEMAS}, [], None
    else:
        classified = categories.loc[categories.ClassificationStatus.eq("classified")]
        passages = passages.merge(
            classified[[*KEY, "SpeedCategory"]], on=KEY, how="left", validate="many_to_one"
        )
        tables, coverage, context = _analyze(passages, parameters, n_jobs)
        analyzed = [c for c in coverage if c["Scope"] == "all" and c["Analyzed"]]
        status = "success" if analyzed else "insufficient_data"
        reason = None if analyzed else "Nenhum par com registros e rounds suficientes em comum"
    output_hashes, output_rows = {}, {}
    for name, rows in tables.items():
        table = pa.Table.from_pylist(json_value(rows), schema=SCHEMAS[name])
        with atomic_target(folder / name) as temporary:
            pq.write_table(table, temporary)
        output_hashes[name] = _sha((folder / name).read_bytes())
        output_rows[name] = table.num_rows
    main = [r for r in tables[CLASSIFIER] if r["Scope"] == "all" and r["Status"] == "success"]
    brake_lift = tables[BRAKE_LIFT]
    heterogeneity = [r for r in tables[HETEROGENEITY] if r["Status"] == "success"]
    transfer = [r for r in tables[TRANSFER] if r["Status"] == "success"]
    robustness = tables[ROBUSTNESS]
    summary = {
        "season": season,
        "session": "Q",
        **provenance,
        "input_fingerprint": fingerprint,
        "generated_at": datetime.now(UTC).isoformat(),
        "action": "written",
        "force": force,
        "status": status,
        "reason": reason,
        "output_sha256": output_hashes,
        "output_rows": output_rows,
        "pairs": coverage,
        "pairs_analyzed": dict(Counter(c["Scope"] for c in coverage if c["Analyzed"])),
        "classifier": [{key: r[key] for key in SUMMARY_KEYS} for r in main],
        "brake_lift": {
            "rows": len(brake_lift),
            "highlights": sum(r["Highlight"] for r in brake_lift),
        },
        "context": context,
        "bracket_robustness": {
            "uniform_above_null_share": {
                r["PairId"]: r["AboveNullShare"]
                for r in robustness
                if r["Scenario"] == "uniform" and r["Target"] == "classifier"
            },
        },
        "category_dependence": {
            "heterogeneity_tests": len(heterogeneity),
            "heterogeneity_holm_below_0_05": [
                f"{r['PairId']}:{r['Feature']}" for r in heterogeneity if r["PValueHolm"] < 0.05
            ],
            "transfer_tests": len(transfer),
            "transfer_without_category_holm_below_0_05": [
                f"{r['PairId']}:{r['Category']}" for r in transfer if r["PValueWithoutHolm"] < 0.05
            ],
        },
        "methodology": {
            "unit": "Piloto × registro da 5.3A: mediana das passagens com BrakeObserved = True e "
            "as três features, com pelo menos min_passages passagens, nas categorias usadas",
            "reference": "Por par e registro: mediana das observações dos outros pilotos, sem os "
            "dois companheiros, com pelo menos min_reference_drivers; relativo = valor menos "
            "referência",
            "pairs": "Dois pilotos da mesma equipe no mesmo round (coluna Team da Etapa 6), "
            "agregados pelos rounds em que correram juntos; prioritários com orientação fixa",
            "paired_difference": "Mediana de A − B nos registros em comum; IC 95% por bootstrap "
            "de rounds; porcentagem de registros com A > B e com A < B",
            "classifier": "StandardScaler + LogisticRegression nas três features relativas; "
            "validação deixando um round de fora; AUC fora da amostra; permutação em blocos por "
            "round (troca A↔B no round inteiro) com retreino; Holm entre os pares de cada escopo",
            "brake_lift": "Taxa de passagens com freio entre as passagens com intervenção "
            "observada e BrakeObserved conhecido, em todas as categorias classificadas",
            "context": "R² de ANOVA (equipe e piloto) dos desvios para a mediana de todos os "
            "pilotos do registro; correlação entre pilotos das medianas em rounds pares e ímpares",
            "category_heterogeneity": "F1, escopo principal: amplitude das medianas de A − B "
            "entre as categorias com min_category_records; nulo embaralhando a categoria dos "
            "registros dentro de cada round; Holm entre pares × features",
            "bracket_robustness": "G, escopo principal: diferenças pareadas e classificador "
            "com valores dentro dos intervalos de amostragem das features; uniform (sorteios "
            "independentes; classificador comparado ao p95 nulo da análise B), both_min e "
            "both_max (viés comum) e extreme_low/extreme_high (limites exatos da diferença "
            "pareada, sem classificador)",
            "category_transfer": "F2, escopo principal: AUC na categoria alvo com o modelo "
            "treinado em todas as categorias e sem a categoria alvo (ambos sem o round testado); "
            "nulo pela permutação em blocos por round com retreino; Holm entre pares × categorias",
            "scope": "Associativo: acerto, pneus, evolução da pista e seleção de voltas não são "
            "controlados; o classificador mede quão distinguíveis são os companheiros",
        },
    }
    write_json(summary, receipt, force=True)
    logger.info(
        "Teammate comparison season=%s: %s pairs=%s classifier_rows=%s",
        season,
        status,
        summary["pairs_analyzed"],
        len(tables[CLASSIFIER]),
    )
    return summary
