"""The small JSON file that remembers when each title was first seen in Bazarr's wanted lists, whether it was
reported, and when it was last searched. A missing or damaged file just means "start fresh"."""

import json
import os
from pathlib import Path
from typing import Any


class StateError(Exception):
    """The state file could not be written."""


def load(path: str) -> dict[str, dict[str, Any]]:
    """The `titles` map; anything that is not the expected shape is dropped."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}
    titles = data.get("titles") if isinstance(data, dict) else None
    if not isinstance(titles, dict):
        return {}
    return {str(k): v for k, v in titles.items() if isinstance(v, dict)}


def save(path: str, titles: dict[str, dict[str, Any]]) -> None:
    tmp = path + ".tmp"
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(tmp).write_text(json.dumps({"titles": titles}))
        os.replace(tmp, path)
    except OSError as e:
        raise StateError(
            f"cannot write {path}: {e}. Mount a writable folder at /data or change LOMBO_SUBS_STATE_FILE."
        ) from e
