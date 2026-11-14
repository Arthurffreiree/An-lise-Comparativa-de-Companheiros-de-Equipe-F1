"""Observações piloto × registro, pares de companheiros por round e referência sem o par.

A observação é a mediana das passagens válidas de um piloto num registro da 5.3A. A referência
de um par num registro é a mediana das observações dos outros pilotos, sem os dois companheiros,
de modo que nenhum valor do par entre na própria referência. Nada é imputado.
"""

import itertools

import pandas as pd

from .parameters import FEATURES, MODEL_FEATURES, PRIORITY_PAIRS

KEY = ["Round", "ComplexId"]
STAGE6_COLUMNS = [
    "Season",
    "Round",
    "Session",
    "Driver",
    "Team",
    "QualifyingSegment",
    "ComplexId",
    "InterventionStatus",
    "BrakeObserved",
    *FEATURES,
    # Limites de amostragem das features do modelo (análise G).
    *[f.replace("Seconds", side) for f in MODEL_FEATURES for side in ("MinSeconds", "MaxSeconds")],
]


def valid_passages(passages, params, scope):
    """Passagens com freio e as três features, nas categorias usadas, filtradas pelo escopo."""
    mask = passages.SpeedCategory.isin(params.categories) & passages.BrakeObserved.eq(True)
    mask &= passages[list(MODEL_FEATURES)].notna().all(axis=1)
    if scope == "without_complementary":
        mask &= ~passages.Round.isin(params.complementary_rounds)
    elif scope == "q1_only":
        mask &= passages.QualifyingSegment.eq(params.sensitivity_segment)
    elif scope != "all":
        raise ValueError(f"Escopo desconhecido: {scope}")
    return passages.loc[mask]


def observations(valid, params):
    """Mediana por piloto e registro; só pilotos com min_passages passagens válidas."""
    columns = ["Season", "Session", "Round", "ComplexId", "SpeedCategory", "Team", "Driver"]
    grouped = valid.groupby(columns, sort=True)
    frame = grouped[list(FEATURES)].median().join(grouped.size().rename("Passages")).reset_index()
    return frame.loc[frame.Passages >= params.min_passages].reset_index(drop=True)


def _orient(a, b):
    for first, second in PRIORITY_PAIRS:
        if {a, b} == {first, second}:
            return first, second
    return tuple(sorted((a, b)))


def teammate_pairs(passages):
    """Pares por round a partir de todas as passagens da Etapa 6 (equipe na coluna Team)."""
    rows = []
    drivers = passages.groupby(["Round", "Team"]).Driver.unique()
    for (round_number, team), names in drivers.items():
        for a, b in itertools.combinations(sorted(names), 2):
            first, second = _orient(a, b)
            rows.append({"Team": team, "DriverA": first, "DriverB": second, "Round": round_number})
    pairs = pd.DataFrame(rows, columns=["Team", "DriverA", "DriverB", "Round"])
    pairs["PairId"] = pairs.Team + ":" + pairs.DriverA + "-" + pairs.DriverB
    return pairs


def pair_observations(obs, pair_rounds, a, b, params):
    """Linhas de A e B nos registros em comum, com referência dos outros pilotos e relativo."""
    in_rounds = obs.loc[obs.Round.isin(pair_rounds)]
    pair = in_rounds.loc[in_rounds.Driver.isin([a, b])]
    both = pair.groupby(KEY).Driver.nunique().eq(2)
    others = in_rounds.loc[~in_rounds.Driver.isin([a, b])]
    reference = others.groupby(KEY)[list(FEATURES)].median()
    reference["ReferenceDrivers"] = others.groupby(KEY).size()
    keys = both[both].index.intersection(
        reference.index[reference.ReferenceDrivers >= params.min_reference_drivers]
    )
    if keys.empty:
        return pd.DataFrame(columns=[*pair.columns, "ReferenceDrivers", "Role"])
    rows = pair.set_index(KEY).loc[keys].reset_index()
    ref = reference.loc[pd.MultiIndex.from_frame(rows[KEY])].reset_index(drop=True)
    rows["ReferenceDrivers"] = ref.ReferenceDrivers.astype(int).to_numpy()
    for feature in FEATURES:
        rows[f"{feature}Reference"] = ref[feature].to_numpy()
        rows[f"{feature}Relative"] = rows[feature] - rows[f"{feature}Reference"]
    rows["Role"] = rows.Driver.map({a: "A", b: "B"})
    return rows.sort_values(["Round", "ComplexId", "Role"]).reset_index(drop=True)


def paired_frame(rows):
    """Uma linha por registro com os valores de A e B lado a lado (sufixos _A e _B)."""
    columns = [*KEY, "SpeedCategory", *FEATURES]
    a = rows.loc[rows.Role.eq("A"), columns]
    b = rows.loc[rows.Role.eq("B"), [*KEY, *FEATURES]]
    return a.merge(b, on=KEY, suffixes=("_A", "_B"), validate="one_to_one")


def global_deviations(obs, params):
    """Desvio de cada observação para a mediana de todos os pilotos no registro (contexto)."""
    counts = obs.groupby(KEY).Driver.transform("size")
    frame = obs.loc[counts >= params.min_reference_drivers].copy()
    for feature in MODEL_FEATURES:
        frame[feature] = frame[feature] - frame.groupby(KEY)[feature].transform("median")
    return frame
