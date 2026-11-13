"""Dataset do K-Means: um registro estrutural por linha, com agregação equilibrada entre pilotos.

Cada piloto contribui com uma mediana (se tiver passagens suficientes); o registro é
representado pela mediana dessas medianas, para que pilotos com mais push laps não dominem.
Nada é imputado: sem cobertura, o registro fica no produto como insufficient_data.
"""

import pandas as pd


def _driver_medians(frame, column, min_driver_passages):
    """Mediana por piloto e quantidade de passagens, só para pilotos com cobertura."""
    values = frame.dropna(subset=[column]).groupby("Driver")[column].agg(["median", "size"])
    return values.loc[values["size"] >= min_driver_passages]


def record_rows(season, round_number, structures, features, params):
    """Uma linha por registro da 5.3A da sessão, com agregados e elegibilidade."""
    rows = []
    ordered = sorted(structures, key=lambda r: r["FirstMarkerIndex"])
    for order, record in enumerate(ordered, 1):
        passages = features.loc[features.ComplexId.eq(record["ComplexId"])]
        speed = _driver_medians(passages, "AnchorSpeedKmh", params.min_driver_passages)
        minimum = _driver_medians(passages, "AssociatedMinSpeedKmh", params.min_driver_passages)
        medians = speed["median"]
        valid_passages, valid_drivers = int(speed["size"].sum()), len(speed)
        eligible = (
            valid_passages >= params.min_valid_passages
            and valid_drivers >= params.min_valid_drivers
        )
        rows.append(
            {
                "Season": season,
                "Round": round_number,
                "Session": "Q",
                "RecordOrder": order,
                "ComplexId": record["ComplexId"],
                "MarkerLabels": list(record["MarkerLabels"]),
                "RowType": record["RowType"],
                "IdentificationStatus": record["IdentificationStatus"],
                "AnchorSpeedPassages": int(passages.AnchorSpeedKmh.notna().sum()),
                "ValidPassages": valid_passages,
                "ValidDrivers": valid_drivers,
                "RepresentativeAnchorSpeedKmh": float(medians.median()) if valid_drivers else None,
                # IQR das medianas dos pilotos (quartis lineares do pandas).
                "SpeedDispersionKmh": float(medians.quantile(0.75) - medians.quantile(0.25))
                if valid_drivers >= 2
                else None,
                "DriverMedianMinKmh": float(medians.min()) if valid_drivers else None,
                "DriverMedianMaxKmh": float(medians.max()) if valid_drivers else None,
                "RepresentativeAssociatedMinSpeedKmh": float(minimum["median"].median())
                if len(minimum)
                else None,
                "AssociatedMinDrivers": len(minimum),
                "ClusterId": None,
                "SpeedRank": None,
                "SpeedCategory": None,
                "CentroidKmh": None,
                "BoundaryDistanceKmh": None,
                "NearBoundary": None,
                "ClassificationStatus": "eligible" if eligible else "insufficient_data",
            }
        )
    return rows


def feature_frame(table):
    """Colunas da Etapa 6 usadas aqui; Driver só agrupa, nunca entra no modelo."""
    columns = ["Driver", "LapNumber", "ComplexId", "AnchorSpeedKmh", "AssociatedMinSpeedKmh"]
    return pd.DataFrame(table.select(columns).to_pydict())
