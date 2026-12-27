"""Peddy's own files, all in ~/.peddy: settings.json, updates.json, peddy.log and pets/ (your own pictures).

Files of other apps are read by the modules in sources/, and never written.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

HOME = Path.home() / ".peddy"
SETTINGS = HOME / "settings.json"
LOG = HOME / "peddy.log"
PETS = HOME / "pets"


def read_json(path: Path) -> dict:
    """{} if the file is missing, broken or being replaced right now."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def save_settings(settings: dict) -> None:
    write_json(SETTINGS, settings)
