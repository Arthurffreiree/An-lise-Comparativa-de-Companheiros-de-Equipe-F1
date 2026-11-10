"""CLI exclusivamente local para âncoras dos marcadores nas push laps de Q."""

import argparse
import logging
from collections.abc import Sequence
from pathlib import Path

from f1_analysis.config.settings import Settings
from f1_analysis.processing.corner_mapping.marker_matching import MappingParameters
from f1_analysis.processing.corner_mapping.pipeline import map_corner_anchors
from f1_analysis.utils.logging import configure_logging
from f1_analysis.utils.push_selection import available_push_telemetry_rounds

logger = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mapeamento local de marcadores nas push laps de Q"
    )
    parser.add_argument("--season", type=int, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--round", type=int)
    group.add_argument("--all", action="store_true", help="Descobrir apenas processed local de Q")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--candidate-count", type=int, default=5)
    parser.add_argument("--candidate-band-meters", type=float, default=10.0)
    parser.add_argument("--ambiguity-delta-meters", type=float, default=2.0)
    parser.add_argument("--distance-warning-meters", type=float, default=25.0)
    parser.add_argument("--max-gap-seconds", type=float, default=1.0)
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args(argv)
    if args.season < 2020 or (args.round is not None and args.round < 1):
        parser.error("--season deve ser >= 2020 (escala X/Y validada); --round deve ser positivo")
    try:
        parameters = MappingParameters(
            **{
                name: getattr(args, name)
                for name in (
                    "candidate_count",
                    "candidate_band_meters",
                    "ambiguity_delta_meters",
                    "distance_warning_meters",
                    "max_gap_seconds",
                )
            }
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
            result = map_corner_anchors(
                args.season,
                round_number,
                force=args.force,
                settings=settings,
                parameters=parameters,
            )
            failed |= result["status"] != "success"
        except Exception:
            logger.exception("Falha no mapeamento season=%s round=%s", args.season, round_number)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
