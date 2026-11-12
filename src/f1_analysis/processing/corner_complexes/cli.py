"""CLI offline da Etapa 5.3A, sem executar as etapas dependentes."""

import argparse
import logging
from dataclasses import asdict
from pathlib import Path

from f1_analysis.config.settings import Settings
from f1_analysis.processing.corner_complexes.parameters import ComplexParameters
from f1_analysis.processing.corner_complexes.pipeline import process_corner_complexes
from f1_analysis.utils.logging import configure_logging
from f1_analysis.utils.push_selection import available_push_telemetry_rounds

logger = logging.getLogger(__name__)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Complexos operacionais de curvas por consenso")
    parser.add_argument("--season", type=int, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--round", type=int)
    group.add_argument("--all", action="store_true", help="Descobrir apenas processed local de Q")
    parser.add_argument("--force", action="store_true")
    for name, value in asdict(ComplexParameters()).items():
        parser.add_argument("--" + name.replace("_", "-"), type=type(value), default=value)
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args(argv)
    if args.season < 1950 or (args.round is not None and args.round < 1):
        parser.error("--season deve ser >= 1950; --round deve ser positivo")
    try:
        parameters = ComplexParameters(
            **{name: getattr(args, name) for name in asdict(ComplexParameters())}
        )
    except ValueError as exc:
        parser.error(str(exc))
    settings = Settings(args.project_root) if args.project_root else Settings()
    configure_logging(settings)
    rounds = available_push_telemetry_rounds(args.season, settings) if args.all else [args.round]
    if not rounds:
        logger.warning("Nenhum processed de Q para season=%s", args.season)
    failed = False
    for round_number in rounds:
        try:
            result = process_corner_complexes(
                args.season,
                round_number,
                force=args.force,
                settings=settings,
                parameters=parameters,
            )
            failed |= result["status"] != "success"
        except Exception:
            logger.exception("Falha nos complexos season=%s round=%s", args.season, round_number)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
