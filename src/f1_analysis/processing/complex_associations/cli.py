"""CLI offline da Etapa 5.4, sem executar as etapas dependentes."""

import argparse
import logging
from pathlib import Path

from f1_analysis.config.settings import Settings
from f1_analysis.processing.complex_associations.pipeline import process_complex_associations
from f1_analysis.utils.logging import configure_logging
from f1_analysis.utils.push_selection import available_push_telemetry_rounds

logger = logging.getLogger(__name__)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Associação de eventos 4.x e mínimos 5.2 às passagens da 5.3B"
    )
    parser.add_argument("--season", type=int, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--round", type=int)
    group.add_argument("--all", action="store_true", help="Descobrir apenas processed local de Q")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args(argv)
    if args.season < 1950 or (args.round is not None and args.round < 1):
        parser.error("--season deve ser >= 1950; --round deve ser positivo")
    settings = Settings(args.project_root) if args.project_root else Settings()
    configure_logging(settings)
    rounds = available_push_telemetry_rounds(args.season, settings) if args.all else [args.round]
    if not rounds:
        logger.warning("Nenhum processed de Q para season=%s", args.season)
    failed = False
    for round_number in rounds:
        try:
            result = process_complex_associations(
                args.season, round_number, force=args.force, settings=settings
            )
            failed |= result["status"] != "success"
        except Exception:
            logger.exception("Falha nas associações season=%s round=%s", args.season, round_number)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
