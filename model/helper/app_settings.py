"""App settings that aren't templates, kept in settings.json next to templates.json.

Today this is only where output files are saved.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from model.helper.app_data import app_data_dir

logger = logging.getLogger(__name__)

SETTINGS_FILENAME = "settings.json"

# Where output files are saved
NEXT_TO_REPORT = "next_to_report"  # the default, as before this setting existed
ASK = "ask"                        # a folder dialog on each run
FOLDER = "folder"                  # one fixed folder
SAVE_MODES = (NEXT_TO_REPORT, ASK, FOLDER)


def settings_path() -> Path:
    return app_data_dir() / SETTINGS_FILENAME


def load_settings(path: Path | None = None) -> dict:
    """The saved settings, or {} if there are none or the file can't be read."""
    path = path or settings_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("Couldn't read %s; using the default settings.", path)
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(settings: dict, path: Path | None = None) -> None:
    path = path or settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def get_save_location(path: Path | None = None) -> tuple[str, str]:
    """(mode, folder). An unknown mode falls back to next to the report."""
    settings = load_settings(path)
    mode = settings.get("save_mode", NEXT_TO_REPORT)
    if mode not in SAVE_MODES:
        mode = NEXT_TO_REPORT
    return mode, str(settings.get("save_folder", "") or "")


def set_save_location(mode: str, folder: str = "", path: Path | None = None) -> None:
    if mode not in SAVE_MODES:
        raise ValueError(f"Unknown save mode: {mode}")
    settings = load_settings(path)
    settings["save_mode"] = mode
    settings["save_folder"] = folder
    save_settings(settings, path)


def get_last_asked_folder(path: Path | None = None) -> str:
    """The folder chosen the last time "Ask each time" opened its dialog."""
    return str(load_settings(path).get("last_asked_folder", "") or "")


def set_last_asked_folder(folder: str, path: Path | None = None) -> None:
    settings = load_settings(path)
    settings["last_asked_folder"] = folder
    save_settings(settings, path)
