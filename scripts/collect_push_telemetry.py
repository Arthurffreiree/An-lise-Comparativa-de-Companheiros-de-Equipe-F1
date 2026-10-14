"""Execute da raiz após instalar o pacote: python scripts/collect_push_telemetry.py --help."""

from f1_analysis.collection.push_telemetry_cli import main

if __name__ == "__main__":
    raise SystemExit(main())
