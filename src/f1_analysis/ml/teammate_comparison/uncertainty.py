"""G: robustez das análises A e B aos intervalos de amostragem das features (brackets).

Cada feature da Etapa 6 é o ponto médio de um intervalo [Min, Max] definido pelas amostras
da telemetria. Os cenários trocam o ponto médio por outros valores possíveis do intervalo:
- uniform: sorteio independente e uniforme dentro do intervalo de cada passagem (realista);
- both_min / both_max: todos os pilotos no limite inferior ou superior (viés comum);
- extreme_low / extreme_high: A no mínimo e B no máximo, e vice-versa. Como a mediana é
  monótona, são os limites exatos da diferença pareada A − B para qualquer posição dentro dos
  intervalos (pior caso, sem classificador).
"""

import numpy as np
from joblib import Parallel, delayed
from sklearn.metrics import roc_auc_score

from .analysis import out_of_fold
from .dataset import observations, pair_observations, paired_frame
from .parameters import MODEL_FEATURES

BRACKETS = {
    feature: (feature.replace("Seconds", "MinSeconds"), feature.replace("Seconds", "MaxSeconds"))
    for feature in MODEL_FEATURES
}
BRACKET_COLUMNS = [column for bounds in BRACKETS.values() for column in bounds]
DETERMINISTIC = ("both_min", "both_max", "extreme_low", "extreme_high")


def bound_passages(valid, side):
    """Todas as passagens no limite inferior (side=0) ou superior (side=1)."""
    return valid.assign(**{f: valid[bounds[side]] for f, bounds in BRACKETS.items()})


def uniform_passages(valid, rng):
    """Um sorteio uniforme por passagem e feature dentro do intervalo."""
    draws = rng.random((len(valid), len(BRACKETS)))
    return valid.assign(
        **{
            f: valid[low] + draws[:, i] * (valid[high] - valid[low])
            for i, (f, (low, high)) in enumerate(BRACKETS.items())
        }
    )


def extreme_passages(valid, a, b, scenario):
    """extreme_low: A no mínimo e B no máximo; extreme_high: A no máximo e B no mínimo."""
    frame = valid.copy()
    is_a, is_b = frame.Driver.eq(a).to_numpy(), frame.Driver.eq(b).to_numpy()
    for feature, (low, high) in BRACKETS.items():
        a_bound, b_bound = (low, high) if scenario == "extreme_low" else (high, low)
        values = frame[feature].to_numpy(copy=True)
        values[is_a] = frame[a_bound].to_numpy()[is_a]
        values[is_b] = frame[b_bound].to_numpy()[is_b]
        frame[feature] = values
    return frame


def pair_data(obs, rounds, a, b, params):
    """Diferenças A − B por registro e entradas do classificador de um par."""
    rows = pair_observations(obs, rounds, a, b, params)
    paired = paired_frame(rows)
    x = rows[[f"{f}Relative" for f in MODEL_FEATURES]].to_numpy(dtype=float)
    y = rows.Role.eq("A").astype(int).to_numpy()
    return paired, x, y, rows.Round.to_numpy()


def _uniform_draw(valid, pairs, params, seed):
    """Um sorteio: medianas de A − B e AUC fora da amostra de cada par."""
    obs = observations(uniform_passages(valid, np.random.default_rng(seed)), params)
    result = {}
    for pair_id, (rounds, a, b) in pairs.items():
        paired, x, y, groups = pair_data(obs, rounds, a, b, params)
        medians = [float(np.median(paired[f"{f}_A"] - paired[f"{f}_B"])) for f in MODEL_FEATURES]
        probability, _ = out_of_fold(x, y, groups, params)
        result[pair_id] = (medians, float(roc_auc_score(y, probability)))
    return result


def uniform_draws(valid, pairs, params, rng, n_jobs=1):
    """Sementes sorteadas antes do paralelismo: o resultado não depende de n_jobs."""
    seeds = rng.integers(0, 2**63 - 1, size=params.uncertainty_draws)
    return Parallel(n_jobs=n_jobs)(
        delayed(_uniform_draw)(valid, pairs, params, int(seed)) for seed in seeds
    )
