"""K-Means unidimensional sobre a velocidade representativa (km/h), sem scaler.

Em 1D a padronização não muda nenhuma atribuição; treinar direto em km/h deixa os centroides
na unidade de interpretação. Os nomes das categorias vêm da ordem dos centroides.
"""

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

from .parameters import CATEGORY_NAMES


def _fit(x, k, params):
    model = KMeans(n_clusters=k, random_state=params.random_state, n_init=params.n_init)
    model.fit(x.reshape(-1, 1))
    return model


def describe(model, x):
    """Centroides ordenados, limites de decisão e tamanhos/faixas por posição de velocidade."""
    centers = model.cluster_centers_.ravel()
    order = np.argsort(centers)
    rank = {int(label): position for position, label in enumerate(order)}
    sorted_centers = centers[order]
    labels = model.labels_
    groups = [x[labels == label] for label in order]
    return {
        "k": int(model.n_clusters),
        "rank_of_cluster": rank,
        "centroids_kmh": [float(c) for c in sorted_centers],
        # Atribuição 1D = centroide mais próximo: os limites são os pontos médios.
        "boundaries_kmh": [float(b) for b in (sorted_centers[:-1] + sorted_centers[1:]) / 2],
        "sizes": [len(g) for g in groups],
        "ranges_kmh": [[float(g.min()), float(g.max())] for g in groups],
        "inertia": float(model.inertia_),
        "silhouette": float(silhouette_score(x.reshape(-1, 1), labels)),
        "names": list(CATEGORY_NAMES[int(model.n_clusters)]),
    }


def evaluate(x, params):
    """Ajusta cada k avaliado; k sem registros suficientes fica registrado como inviável."""
    models, summary = {}, []
    for k in params.evaluated_k:
        if len(x) <= k:
            summary.append({"k": k, "status": "insufficient_records", "records": len(x)})
            continue
        models[k] = _fit(x, k, params)
        summary.append({"status": "fitted", **describe(models[k], x)})
    return models, summary


def classify(rows, model, x):
    """Preenche cluster, posição, categoria, centroide e distância à fronteira dos elegíveis."""
    info = describe(model, x)
    boundaries = np.array(info["boundaries_kmh"])
    eligible = [row for row in rows if row["ClassificationStatus"] == "eligible"]
    for row, label in zip(eligible, model.labels_, strict=True):
        rank = info["rank_of_cluster"][int(label)]
        speed = row["RepresentativeAnchorSpeedKmh"]
        distance = float(np.abs(boundaries - speed).min())
        dispersion = row["SpeedDispersionKmh"]
        row.update(
            ClusterId=int(label),
            SpeedRank=rank,
            SpeedCategory=info["names"][rank],
            CentroidKmh=info["centroids_kmh"][rank],
            BoundaryDistanceKmh=distance,
            # Perto da fronteira: a distância não supera a dispersão entre pilotos (IQR).
            NearBoundary=bool(dispersion is not None and distance <= dispersion),
            ClassificationStatus="classified",
        )
    return info
