"""Manifesto JSON simples para execução sequencial e histórico de tentativas."""

from datetime import UTC, datetime

from f1_analysis.collection.circuit_collector import circuit_distance_coverage
from f1_analysis.config.settings import Settings
from f1_analysis.utils.paths import (
    SessionKey,
    circuit_path,
    laps_path,
    session_path,
    telemetry_dir,
)
from f1_analysis.utils.storage import read_json, write_json


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def load_manifest(settings: Settings) -> dict:
    path = settings.raw_data_dir / "manifest.json"
    if not path.exists():
        return {"schema_version": 1, "sessions": {}, "attempts": []}
    manifest = read_json(path)
    if manifest.get("schema_version") != 1:
        raise ValueError(f"Unsupported manifest version: {path}")
    if not isinstance(manifest.get("sessions"), dict) or not isinstance(
        manifest.get("attempts"), list
    ):
        raise ValueError(f"Invalid manifest structure: {path}")
    return manifest


def find_local_key(
    season: int, event: int | str, session: str, settings: Settings
) -> SessionKey | None:
    """Resolva round diretamente e nomes já conhecidos sem chamadas externas."""
    if isinstance(event, int):
        return SessionKey(season, event, session)
    query = event.strip().casefold()
    matches = []
    for entry in load_manifest(settings)["sessions"].values():
        if entry["season"] == season and entry["session"] == session:
            if query in {alias.casefold() for alias in entry.get("aliases", [])}:
                matches.append(SessionKey(season, entry["round"], session))
    # Um circuito pode sediar dois GPs na mesma temporada; deixe a API resolver.
    return matches[0] if len(matches) == 1 else None


def record_attempt(
    settings: Settings, attempt: dict, key: SessionKey | None, metadata: dict | None = None
) -> None:
    """Atualize existência real e preserve falhas históricas, inclusive de resolução."""
    manifest = load_manifest(settings)
    manifest["attempts"].append(attempt)
    manifest["updated_at"] = utc_now()
    if key is not None:
        entry = manifest["sessions"].setdefault(
            key.id,
            {
                "season": key.season,
                "round": key.round,
                "session": key.session,
                "aliases": [],
                "collected_at": None,
            },
        )
        aliases = set(entry["aliases"])
        if isinstance(attempt["event"], str):
            aliases.add(attempt["event"].strip())
        if metadata:
            entry["event_name"] = metadata.get("event_name")
            aliases.update(
                str(metadata[field])
                for field in ("event_name", "official_event_name", "location", "circuit")
                if metadata.get(field)
            )
        entry["aliases"] = sorted(aliases)
        entry["artifacts"] = {
            "session": session_path(key, settings).is_file(),
            "laps": laps_path(key, settings).is_file(),
            "circuit": circuit_path(key, settings).is_file(),
            "telemetry_files": len(list(telemetry_dir(key, settings).glob("*/lap=*.parquet"))),
        }
        entry["artifacts"]["telemetry"] = entry["artifacts"]["telemetry_files"] > 0
        coverage = circuit_distance_coverage(circuit_path(key, settings))
        entry["artifacts"]["circuit_distance_coverage"] = coverage
        if entry["artifacts"]["circuit"]:
            entry["artifacts"]["circuit_distance_status"] = (
                "complete" if coverage["complete"] else "incomplete"
            )
        else:
            entry["artifacts"]["circuit_distance_status"] = "missing"
        entry["last_attempt_at"] = attempt["finished_at"]
        entry["last_status"] = attempt["status"]
        entry["last_failures"] = attempt["failures"]
        if attempt.get("operation") == "push_telemetry":
            # Fotografia da última solicitação; nunca participa da seleção de voltas.
            # Proveniência por volta e erros ficam no histórico de attempts.
            entry["push_telemetry"] = {
                field: attempt[field]
                for field in (
                    "selection_path",
                    "selection_sha256",
                    "selection_threshold",
                    "finished_at",
                    "selected_laps",
                    "selected_drivers",
                    "already_available",
                    "collected",
                    "skipped",
                    "available",
                    "partial",
                    "failed",
                    "missing_selected_laps",
                    "ambiguous_selected_laps",
                    "status",
                )
            }
        if attempt["status"] == "success":
            entry["collected_at"] = attempt["finished_at"]
    write_json(manifest, settings.raw_data_dir / "manifest.json", force=True)
