"""CLI local de eventos de acelerador e condições dos pedais."""

import argparse
import logging
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from f1_analysis.config.settings import Settings
from f1_analysis.processing.telemetry.car_quality import CarQualityParameters, add_quality_arguments
from f1_analysis.processing.telemetry.throttle_events import ThrottleParameters
from f1_analysis.processing.telemetry.throttle_pipeline import process_throttle_events
from f1_analysis.utils.logging import configure_logging
from f1_analysis.utils.push_selection import available_push_telemetry_rounds

logger = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Eventos locais de acelerador nas push laps de Q",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--season", type=int, required=True)
    rounds = parser.add_mutually_exclusive_group(required=True)
    rounds.add_argument("--round", type=int)
    rounds.add_argument(
        "--all", action="store_true", help="Descobrir somente qualifying processed local"
    )
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--project-root", type=Path)
    defaults = asdict(ThrottleParameters())
    descriptions = {
        "near_zero_throttle": "Throttle próximo de zero: <= limite, em %",
        "full_throttle": "Full throttle: >= limite, em %",
        "minimum_reduction": "Amplitude mínima de redução, em pontos percentuais",
        "minimum_reapplication": "Amplitude mínima de reaplicação, em pontos percentuais",
        "overlap_throttle": "Overlap operacional: > limite, em %",
        "max_gap_seconds": "Gap máximo para continuidade observada, em segundos",
    }
    for name, value in defaults.items():
        parser.add_argument(
            "--" + name.replace("_", "-"), type=float, default=value, help=descriptions[name]
        )
    add_quality_arguments(parser)
    args = parser.parse_args(argv)
    if args.season < 1950 or (args.round is not None and args.round < 1):
        parser.error("--season deve ser >= 1950 e --round positivo")
    try:
        quality_parameters = CarQualityParameters(
            **{name: getattr(args, name) for name in asdict(CarQualityParameters())}
        )
        parameters = ThrottleParameters(**{name: getattr(args, name) for name in defaults})
    except ValueError as exc:
        parser.error(str(exc))
    settings = Settings(args.project_root) if args.project_root else Settings()
    configure_logging(settings)
    discovered = (
        available_push_telemetry_rounds(args.season, settings) if args.all else [args.round]
    )
    if not discovered:
        logger.warning("Nenhum qualifying processed local para season=%s", args.season)
    failed = False
    for round_number in discovered:
        try:
            result = process_throttle_events(
                args.season,
                round_number,
                force=args.force,
                settings=settings,
                parameters=parameters,
                quality_parameters=quality_parameters,
            )
            failed |= result["status"] != "success"
        except Exception:
            logger.exception("Falha no throttle season=%s round=%s", args.season, round_number)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
