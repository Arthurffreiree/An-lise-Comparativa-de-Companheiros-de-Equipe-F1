"""Execute da raiz após instalar o pacote: python scripts/process_telemetry_events.py --help."""

from f1_analysis.processing.telemetry.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
