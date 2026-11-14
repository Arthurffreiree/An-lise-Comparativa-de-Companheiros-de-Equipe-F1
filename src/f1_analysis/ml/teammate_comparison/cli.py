"""CLI offline da Etapa 7B, sem executar as etapas dependentes."""

import argparse
import logging
from pathlib import Path

from f1_analysis.config.settings import Settings
from f1_analysis.ml.teammate_comparison.parameters import ComparisonParameters
from f1_analysis.ml.teammate_comparison.pipeline import compare_teammates
from f1_analysis.utils.logging import configure_logging

logger = logging.getLogger(__name__)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Comparação de intervenções entre companheiros de equipe (Etapa 7B)"
    )
    defaults = ComparisonParameters()
    parser.add_argument("--season", type=int, required=True)
    parser.add_argument("--permutations", type=int, default=defaults.permutations)
    parser.add_argument("--bootstrap-samples", type=int, default=defaults.bootstrap_samples)
    parser.add_argument("--random-state", type=int, default=defaults.random_state)
    parser.add_argument(
        "--n-jobs",
        type=int,
        default=-1,
        help="processos das permutações (não altera o resultado; -1 usa todos os núcleos)",
    )
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args(argv)
    if args.season < 1950:
        parser.error("--season deve ser >= 1950")
    try:
        parameters = ComparisonParameters(
            permutations=args.permutations,
            bootstrap_samples=args.bootstrap_samples,
            random_state=args.random_state,
        )
    except ValueError as exc:
        parser.error(str(exc))
    settings = Settings(args.project_root) if args.project_root else Settings()
    configure_logging(settings)
    try:
        result = compare_teammates(
            args.season,
            force=args.force,
            settings=settings,
            parameters=parameters,
            n_jobs=args.n_jobs,
        )
    except Exception:
        logger.exception("Falha na comparação entre companheiros season=%s", args.season)
        return 1
    return int(result["status"] != "success")


if __name__ == "__main__":
    raise SystemExit(main())
