"""CLI da coleta de telemetria selecionada pelo processed de classificação."""

import argparse
import logging
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from f1_analysis.collection.push_telemetry_collector import (
    available_push_telemetry_rounds,
    collect_push_telemetry,
)
from f1_analysis.config.settings import Settings
from f1_analysis.utils.logging import configure_logging

logger = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    """Retorne 0 para sucesso/skip, 1 para falhas e 2 para argumentos inválidos."""
    parser = argparse.ArgumentParser(description="Coleta de telemetria das push laps locais de Q")
    parser.add_argument("--season", type=int, required=True)
    events = parser.add_mutually_exclusive_group(required=True)
    events.add_argument("--round", type=int)
    events.add_argument(
        "--all", action="store_true", help="Somente rounds com processed de Q local"
    )
    parser.add_argument(
        "--force", action="store_true", help="Regenerar somente as push laps atuais"
    )
    parser.add_argument("--project-root", type=Path, help="Raiz dos dados e logs")
    args = parser.parse_args(argv)
    if args.season < 1950:
        parser.error("--season deve ser >= 1950")
    if args.round is not None and args.round < 1:
        parser.error("--round deve ser positivo")
    settings = Settings(args.project_root) if args.project_root else Settings()
    configure_logging(settings)
    rounds = available_push_telemetry_rounds(args.season, settings) if args.all else [args.round]
    if not rounds:
        logger.warning("No local qualifying processed found for season=%s", args.season)
        return 0
    statuses = Counter()
    for round_number in rounds:
        try:
            result = collect_push_telemetry(
                args.season, round_number, force=args.force, settings=settings
            )
        except Exception:
            logger.exception("Push telemetry interrupted by infrastructure/audit failure")
            return 1
        statuses[result["status"]] += 1
    logger.info("Push telemetry events: %s", dict(statuses))
    return int(bool(statuses["partial"] or statuses["failed"]))


if __name__ == "__main__":
    raise SystemExit(main())
