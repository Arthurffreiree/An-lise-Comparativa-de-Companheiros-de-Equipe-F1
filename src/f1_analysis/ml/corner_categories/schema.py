"""Schema explícito de corner_categories.parquet (uma linha por registro da 5.3A)."""

import pyarrow as pa

from .parameters import SCHEMA_VERSION

OUTPUT = "corner_categories.parquet"
MODEL = "kmeans_model.joblib"

CATEGORY_SCHEMA = pa.schema(
    [
        # Identidade do registro estrutural (5.3A), compartilhada por pilotos e voltas.
        pa.field("Season", pa.int64()),
        pa.field("Round", pa.int64()),
        pa.field("Session", pa.string()),
        pa.field("RecordOrder", pa.int64()),
        pa.field("ComplexId", pa.string()),
        pa.field("MarkerLabels", pa.list_(pa.field("element", pa.string()))),
        pa.field("RowType", pa.string()),
        pa.field("IdentificationStatus", pa.string()),
        # Dataset do K-Means: mediana das medianas por piloto de AnchorSpeedKmh (Etapa 6).
        pa.field("AnchorSpeedPassages", pa.int64()),
        pa.field("ValidPassages", pa.int64()),
        pa.field("ValidDrivers", pa.int64()),
        pa.field("RepresentativeAnchorSpeedKmh", pa.float64()),
        pa.field("SpeedDispersionKmh", pa.float64()),
        pa.field("DriverMedianMinKmh", pa.float64()),
        pa.field("DriverMedianMaxKmh", pa.float64()),
        # Descritivo, fora do treinamento.
        pa.field("RepresentativeAssociatedMinSpeedKmh", pa.float64()),
        pa.field("AssociatedMinDrivers", pa.int64()),
        # Resultado: rótulo original do modelo, posição pelo centroide e nome interpretável.
        pa.field("ClusterId", pa.int64()),
        pa.field("SpeedRank", pa.int64()),
        pa.field("SpeedCategory", pa.string()),
        pa.field("CentroidKmh", pa.float64()),
        pa.field("BoundaryDistanceKmh", pa.float64()),
        pa.field("NearBoundary", pa.bool_()),
        pa.field("ClassificationStatus", pa.string()),
    ],
    metadata={b"f1_analysis.corner_categories_schema_version": SCHEMA_VERSION.encode("ascii")},
)
