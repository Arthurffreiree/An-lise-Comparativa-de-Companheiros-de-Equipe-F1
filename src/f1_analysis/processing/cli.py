"""CLI independente para preparar somente classificações já disponíveis localmente."""

import argparse
import logging
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from f1_analysis.config.settings import Settings
from f1_analysis.processing.qualifying_laps import (
    PUSH_LAP_THRESHOLD,
    available_qualifying_rounds,
    process_qualifying_event,
    validate_push_threshold,
)
from f1_analysis.utils.logging import configure_logging

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preparação local de voltas de classificação (Q)")
    parser.add_argument("--season", type=int, required=True)
    events = parser.add_mutually_exclusive_group(required=True)
    events.add_argument("--round", type=int)
    events.add_argument(
        "--all", action="store_true", help="Processar apenas rounds com raw de Q local"
    )
    parser.add_argument("--push-threshold", type=float, default=PUSH_LAP_THRESHOLD)
    parser.add_argument("--force", action="store_true", help="Regenerar apenas o arquivo processed")
    parser.add_argument("--project-root", type=Path, help="Raiz dos dados e logs")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Retorne 0 para sucesso/skip, 1 para falhas e 2 para argumentos inválidos."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.season < 1950:
        parser.error("--season deve ser >= 1950")
    if args.round is not None and args.round < 1:
        parser.error("--round deve ser positivo")
    try:
        validate_push_threshold(args.push_threshold)
    except ValueError as exc:
        parser.error(str(exc))
    settings = Settings(args.project_root) if args.project_root else Settings()
    configure_logging(settings)
    rounds = available_qualifying_rounds(args.season, settings) if args.all else [args.round]
    if not rounds:
        logger.warning(
            "No local qualifying raw found for season=%s; nothing processed", args.season
        )
        return 0
    statuses = Counter()
    for round_number in rounds:
        try:
            result = process_qualifying_event(
                args.season,
                round_number,
                push_threshold=args.push_threshold,
                force=args.force,
                settings=settings,
            )
            statuses[result["status"]] += 1
        except Exception:
            logger.exception(
                "Qualifying processing failed: season=%s round=%s", args.season, round_number
            )
            statuses["failed"] += 1
    logger.info(
        "Processing summary: total=%s success=%s skipped=%s failed=%s",
        len(rounds),
        statuses["success"],
        statuses["skipped"],
        statuses["failed"],
    )
    return int(bool(statuses["failed"]))


if __name__ == "__main__":
    raise SystemExit(main())
