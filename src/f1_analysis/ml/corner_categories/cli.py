"""CLI offline da Etapa 7A, sem executar as etapas dependentes."""

import argparse
import logging
from pathlib import Path

from f1_analysis.config.settings import Settings
from f1_analysis.ml.corner_categories.parameters import CategoryParameters
from f1_analysis.ml.corner_categories.pipeline import train_corner_categories
from f1_analysis.utils.logging import configure_logging

logger = logging.getLogger(__name__)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Categorias de velocidade dos registros da 5.3A com K-Means (Etapa 7A)"
    )
    defaults = CategoryParameters()
    parser.add_argument("--season", type=int, required=True)
    parser.add_argument("--n-clusters", type=int, default=defaults.n_clusters)
    parser.add_argument("--random-state", type=int, default=defaults.random_state)
    parser.add_argument("--n-init", type=int, default=defaults.n_init)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args(argv)
    if args.season < 1950:
        parser.error("--season deve ser >= 1950")
    try:
        parameters = CategoryParameters(
            n_clusters=args.n_clusters, random_state=args.random_state, n_init=args.n_init
        )
    except ValueError as exc:
        parser.error(str(exc))
    settings = Settings(args.project_root) if args.project_root else Settings()
    configure_logging(settings)
    try:
        result = train_corner_categories(
            args.season, force=args.force, settings=settings, parameters=parameters
        )
    except Exception:
        logger.exception("Falha nas categorias de curvas season=%s", args.season)
        return 1
    return int(result["status"] != "success")


if __name__ == "__main__":
    raise SystemExit(main())
