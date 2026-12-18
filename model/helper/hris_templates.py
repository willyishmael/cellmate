"""The HRIS export layout, kept as editable templates.

Each HRIS type has one template named "HRIS". The compares always use it, and
it can be edited in the Templates tab. If it is missing, the app adds it on
start with the layout the compares used before it became editable.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from model.helper.app_data import ensure_templates_json

logger = logging.getLogger(__name__)

HRIS_TEMPLATE_NAME = "HRIS"
HRIS_ATTENDANCE = "hris_attendance"  # read by the Attendance compare
HRIS_OVERTIME = "hris_overtime"      # read by the Overtime and OPTDRV Overtime compares

# Values are strings, like every other template setting
DEFAULT_HRIS_SETTINGS: dict[str, dict[str, str]] = {
    HRIS_ATTENDANCE: {
        "employee_id_column": "1",
        "date_header_row": "1",
        "data_start_row": "2",
        "first_date_column": "5",
    },
    HRIS_OVERTIME: {
        "employee_id_column": "3",
        "date_header_row": "1",
        "data_start_row": "2",
        "first_date_column": "8",
    },
}


def ensure_hris_templates(path: Path | str | None = None) -> list[str]:
    """Add each HRIS template that is missing from the templates file, and save.

    Other templates are left as they are. A file that can't be read is not touched.
    Returns the template types that were added.
    """
    path = Path(path) if path is not None else ensure_templates_json()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("Couldn't read %s, so the HRIS templates weren't checked.", path)
        return []

    templates = data["templates"] if isinstance(data, dict) else data
    if not isinstance(templates, list):
        logger.warning("Unexpected layout in %s, so the HRIS templates weren't checked.", path)
        return []

    present = {
        t.get("template_type")
        for t in templates
        if isinstance(t, dict) and t.get("name") == HRIS_TEMPLATE_NAME
    }
    added = [t for t in DEFAULT_HRIS_SETTINGS if t not in present]
    if not added:
        return []

    for template_type in added:
        templates.append({
            "name": HRIS_TEMPLATE_NAME,
            "template_type": template_type,
            "settings": dict(DEFAULT_HRIS_SETTINGS[template_type]),
        })
        logger.info("Added the %s template (%s) with the standard HRIS layout.", HRIS_TEMPLATE_NAME, template_type)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return added
