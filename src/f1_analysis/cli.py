"""CLI da infraestrutura de coleta, disponível como script e entry point."""

import argparse
import logging
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from f1_analysis.collection.pipeline import collect_event, collect_season
from f1_analysis.config.settings import Settings
from f1_analysis.utils.logging import configure_logging
from f1_analysis.utils.paths import driver_identifier, normalize_session

logger = logging.getLogger(__name__)


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Use um inteiro positivo")
    return number


def build_parser() -> argparse.ArgumentParser:
    """Crie o parser sem acesso ao disco ou à rede."""
    parser = argparse.ArgumentParser(description="Coleta e armazenamento de dados FastF1")
    parser.add_argument("--season", type=positive_int, required=True)
    events = parser.add_mutually_exclusive_group(required=True)
    events.add_argument("--round", type=positive_int)
    events.add_argument("--event", help="Nome do evento, GP ou local reconhecido pelo FastF1")
    events.add_argument("--all", action="store_true", help="Percorrer o calendário da temporada")
    parser.add_argument("--session", type=normalize_session, default="Q")
    parser.add_argument("--telemetry", action="store_true", help="Salvar telemetria por volta")
    parser.add_argument(
        "--drivers",
        nargs="+",
        type=driver_identifier,
        help="Siglas ou números; sem esta opção, --telemetry inclui todos",
    )
    parser.add_argument("--force", action="store_true", help="Regenerar arquivos usando o cache")
    parser.add_argument("--project-root", type=Path, help="Raiz alternativa para dados e logs")
    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.season < 1950:
        parser.error("--season deve ser >= 1950")
    if args.drivers and not args.telemetry:
        parser.error("--drivers requer --telemetry")
    if args.event is not None and not args.event.strip():
        parser.error("--event não pode ser vazio")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    """Retorne 0 para sucesso/skip e 1 quando houver falhas registradas."""
    args = parse_args(argv)
    settings = Settings(args.project_root) if args.project_root else Settings()
    configure_logging(settings)
    options = {
        "session_type": args.session,
        "telemetry": args.telemetry,
        "drivers": args.drivers,
        "force": args.force,
        "settings": settings,
    }
    try:
        if args.all:
            results = collect_season(args.season, **options)
        else:
            event = args.round if args.round is not None else args.event
            results = [collect_event(args.season, event, **options)]
    except Exception:
        logger.exception("Coleta interrompida por falha na infraestrutura local")
        return 1
    summary = Counter(result["status"] for result in results)
    logger.info(
        "Resumo: total=%s success=%s skipped=%s partial=%s failed=%s",
        len(results),
        summary["success"],
        summary["skipped"],
        summary["partial"],
        summary["failed"],
    )
    return int(bool(summary["partial"] or summary["failed"]))


if __name__ == "__main__":
    raise SystemExit(main())
