"""Small JSON-backed store for listing keys already sent to Discord."""

import json
from pathlib import Path


def load_seen_keys(path: Path) -> set[str]:
    """Load persisted keys; malformed state is an error, not an empty store."""
    if not path.exists():
        return set()

    values = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
        raise ValueError(f"Seen-jobs state must be a JSON list of strings: {path}")
    return set(values)


def save_seen_keys(path: Path, keys: set[str]) -> None:
    """Write state atomically so an interrupted run does not leave partial JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(sorted(keys), indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)
