"""Comparação pareada, classificador por par, freio × alívio e contexto equipe × piloto.

- Diferença pareada: mediana de A − B nos registros em comum, intervalo por bootstrap de rounds
  (registros do mesmo round compartilham condições) e porcentagem de registros com A > B.
- Classificador: StandardScaler + regressão logística, validação deixando um round de fora,
  AUC fora da amostra e permutação em blocos por round (troca A↔B no round inteiro), com
  retreino completo; p-valores corrigidos por Holm entre os pares.
- Dependência da categoria da 7A: heterogeneidade das diferenças entre categorias (F1) e
  transferência do classificador para uma categoria não vista no treino (F2).
"""

import zlib

import numpy as np
from joblib import Parallel, delayed
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .parameters import MODEL_FEATURES


def rng_for(params, *labels):
    """Gerador determinístico por análise (crc32 é estável entre execuções; hash não é)."""
    key = zlib.crc32("|".join(map(str, labels)).encode("utf-8"))
    return np.random.default_rng([params.random_state, key])


def round_bootstrap(values, rounds, samples, rng):
    """Intervalo de 95% da mediana reamostrando rounds inteiros com reposição."""
    unique = np.unique(rounds)
    by_round = [values[rounds == r] for r in unique]
    stats = np.empty(samples)
    for i in range(samples):
        pick = rng.integers(0, len(unique), len(unique))
        stats[i] = np.median(np.concatenate([by_round[j] for j in pick]))
    low, high = np.quantile(stats, [0.025, 0.975])
    return float(low), float(high)


def paired_difference(values, rounds, params, rng, min_records):
    """Resumo de A − B; insufficient_data abaixo do mínimo de registros ou com um só round."""
    keep = ~np.isnan(values)
    values, rounds = values[keep], rounds[keep]
    summary = {"Records": int(len(values)), "Rounds": int(len(np.unique(rounds)))}
    if summary["Records"] < min_records or summary["Rounds"] < 2:
        return {**summary, "Status": "insufficient_data"}
    low, high = round_bootstrap(values, rounds, params.bootstrap_samples, rng)
    return {
        **summary,
        "MedianDifference": float(np.median(values)),
        "CiLow": low,
        "CiHigh": high,
        "ShareAGreater": float(np.mean(values > 0)),
        "ShareBGreater": float(np.mean(values < 0)),
        "Status": "success",
    }


def _model(params):
    return make_pipeline(StandardScaler(), LogisticRegression(C=params.logistic_c))


def out_of_fold(x, y, groups, params):
    """Probabilidades de cada round com o modelo treinado nos outros; coeficientes por fold."""
    probability = np.empty(len(y))
    coefficients = []
    for r in np.unique(groups):
        test = groups == r
        model = _model(params).fit(x[~test], y[~test])
        probability[test] = model.predict_proba(x[test])[:, 1]
        coefficients.append(model[-1].coef_[0])
    return probability, np.array(coefficients)


def _null_auc(x, y, groups, params):
    probability, _ = out_of_fold(x, y, groups, params)
    return roc_auc_score(y, probability)


def classify_pair(x, y, groups, params, rng, n_jobs=1):
    """AUC fora da amostra, nulo por permutação em blocos de round e coeficientes padronizados."""
    probability, folds = out_of_fold(x, y, groups, params)
    auc = float(roc_auc_score(y, probability))
    rounds = np.unique(groups)
    position = np.searchsorted(rounds, groups)
    # Sorteio de todas as trocas antes do paralelismo: o resultado não depende de n_jobs.
    flips = rng.integers(0, 2, size=(params.permutations, len(rounds))).astype(bool)
    permuted = [np.where(flip[position], 1 - y, y) for flip in flips]
    null = np.array(
        Parallel(n_jobs=n_jobs)(delayed(_null_auc)(x, yp, groups, params) for yp in permuted)
    )
    coefficients = _model(params).fit(x, y)[-1].coef_[0]
    stability = (np.sign(folds) == np.sign(coefficients)).mean(axis=0)
    return {
        "Auc": auc,
        "NullAucMedian": float(np.median(null)),
        "NullAucP95": float(np.quantile(null, 0.95)),
        "PValue": float((1 + np.sum(null >= auc)) / (1 + len(null))),
        **{f"Coef{f}": float(c) for f, c in zip(MODEL_FEATURES, coefficients, strict=True)},
        **{f"SignStability{f}": float(s) for f, s in zip(MODEL_FEATURES, stability, strict=True)},
        "Status": "success",
    }


def category_heterogeneity(values, rounds, categories, eligible, params, rng):
    """F1: amplitude das medianas de A − B entre categorias e nulo por permutação.

    O nulo embaralha a categoria dos registros dentro de cada round, preservando a estrutura
    de rounds e o tamanho de cada categoria em cada round.
    """
    keep = np.isin(categories, eligible)
    values, rounds, categories = values[keep], rounds[keep], categories[keep]

    def spread(labels):
        return float(np.ptp([np.median(values[labels == c]) for c in eligible]))

    observed = spread(categories)
    blocks = [np.flatnonzero(rounds == r) for r in np.unique(rounds)]
    null = np.empty(params.permutations)
    for i in range(params.permutations):
        shuffled = categories.copy()
        for block in blocks:
            shuffled[block] = categories[rng.permutation(block)]
        null[i] = spread(shuffled)
    return {
        "Range": observed,
        "NullRangeMedian": float(np.median(null)),
        "NullRangeP95": float(np.quantile(null, 0.95)),
        "PValue": float((1 + np.sum(null >= observed)) / (1 + len(null))),
        "Status": "success",
    }


def _transfer_aucs(x, y, groups, target, params):
    """AUC na categoria alvo: modelo treinado com todas as categorias e sem a categoria alvo.

    Os dois modelos deixam o round testado de fora; o segundo também deixa a categoria alvo.
    """
    with_target, without_target = np.empty(len(y)), np.empty(len(y))
    for r in np.unique(groups[target]):
        test = target & (groups == r)
        train = groups != r
        model = _model(params).fit(x[train], y[train])
        with_target[test] = model.predict_proba(x[test])[:, 1]
        model = _model(params).fit(x[train & ~target], y[train & ~target])
        without_target[test] = model.predict_proba(x[test])[:, 1]
    return (
        roc_auc_score(y[target], with_target[target]),
        roc_auc_score(y[target], without_target[target]),
    )


def category_transfer(x, y, groups, target, params, rng, n_jobs=1):
    """F2: o padrão aprendido nas outras categorias reconhece o piloto na categoria alvo?

    Nulo pela mesma permutação em blocos por round do classificador, com retreino dos dois
    modelos a cada permutação.
    """
    auc_all, auc_without = _transfer_aucs(x, y, groups, target, params)
    rounds = np.unique(groups)
    position = np.searchsorted(rounds, groups)
    flips = rng.integers(0, 2, size=(params.permutations, len(rounds))).astype(bool)
    null = np.array(
        Parallel(n_jobs=n_jobs)(
            delayed(_transfer_aucs)(x, np.where(flip[position], 1 - y, y), groups, target, params)
            for flip in flips
        )
    )

    def p_value(observed, column):
        return float((1 + np.sum(null[:, column] >= observed)) / (1 + len(null)))

    return {
        "AucAllCategories": float(auc_all),
        "NullAllP95": float(np.quantile(null[:, 0], 0.95)),
        "PValueAll": p_value(auc_all, 0),
        "AucWithoutCategory": float(auc_without),
        "NullWithoutP95": float(np.quantile(null[:, 1], 0.95)),
        "PValueWithout": p_value(auc_without, 1),
        "AucDrop": float(auc_all - auc_without),
        "Status": "success",
    }


def holm(p_values):
    """Correção de Holm (passo descendente, monotônica, limitada a 1)."""
    p = np.asarray(p_values, dtype=float)
    adjusted = np.empty(len(p))
    running = 0.0
    for rank, index in enumerate(np.argsort(p, kind="stable")):
        running = max(running, min(1.0, (len(p) - rank) * p[index]))
        adjusted[index] = running
    return adjusted


def anova_r2(frame, column, key):
    """Fração da variância explicada pela média do grupo (ANOVA de um fator)."""
    total = ((frame[column] - frame[column].mean()) ** 2).sum()
    within = ((frame[column] - frame.groupby(key)[column].transform("mean")) ** 2).sum()
    return float(1 - within / total) if total > 0 else None


def split_half(frame, column, min_observations):
    """Correlação entre pilotos das medianas em rounds pares e ímpares (persistência do sinal)."""
    halves = []
    for parity in (0, 1):
        part = frame.loc[frame.Round % 2 == parity]
        grouped = part.groupby("Driver")[column]
        halves.append(grouped.median().loc[grouped.size() >= min_observations])
    joined = halves[0].to_frame("even").join(halves[1].rename("odd"), how="inner")
    if len(joined) < 3:
        return {"drivers": len(joined), "correlation": None}
    return {"drivers": len(joined), "correlation": float(joined.even.corr(joined.odd))}
