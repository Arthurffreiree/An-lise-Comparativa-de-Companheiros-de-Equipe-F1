"""CLI de processamento temporal exclusivamente local."""

import argparse
import logging
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from f1_analysis.config.settings import Settings
from f1_analysis.processing.telemetry.car_quality import CarQualityParameters, add_quality_arguments
from f1_analysis.processing.telemetry.pipeline import process_telemetry_events
from f1_analysis.processing.telemetry.temporal_validation import Parameters
from f1_analysis.utils.logging import configure_logging
from f1_analysis.utils.push_selection import available_push_telemetry_rounds

logger = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Eventos de frenagem das push laps locais de Q")
    parser.add_argument("--season", type=int, required=True)
    events = parser.add_mutually_exclusive_group(required=True)
    events.add_argument("--round", type=int)
    events.add_argument(
        "--all", action="store_true", help="Descobrir GPs apenas pelo processed de Q"
    )
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--max-gap-seconds", type=float, default=1.0)
    parser.add_argument(
        "--position-warning-ms",
        type=float,
        default=150.0,
        help="Compatibilidade com a Etapa 4; sem efeito nas janelas da Etapa 4.1",
    )
    parser.add_argument("--project-root", type=Path)
    add_quality_arguments(parser)
    args = parser.parse_args(argv)
    if args.season < 1950 or (args.round is not None and args.round < 1):
        parser.error("--season deve ser >= 1950 e --round deve ser positivo")
    try:
        quality_parameters = CarQualityParameters(
            **{name: getattr(args, name) for name in asdict(CarQualityParameters())}
        )
        parameters = Parameters(args.max_gap_seconds, args.position_warning_ms)
    except ValueError as exc:
        parser.error(str(exc))
    settings = Settings(args.project_root) if args.project_root else Settings()
    configure_logging(settings)
    rounds = available_push_telemetry_rounds(args.season, settings) if args.all else [args.round]
    if not rounds:
        logger.warning("Nenhum processed de Q local para season=%s", args.season)
    failed = False
    for round_number in rounds:
        try:
            result = process_telemetry_events(
                args.season,
                round_number,
                force=args.force,
                settings=settings,
                parameters=parameters,
                quality_parameters=quality_parameters,
            )
            failed |= result["status"] != "success"
        except Exception:
            logger.exception("Falha no processamento season=%s round=%s", args.season, round_number)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
