"""The HRIS export layout read from the "HRIS" templates, and the start check that adds them."""

import json

import pytest

from conftest import (
    END,
    EXPECTED,
    MSC_ATTENDANCE,
    MSC_OVERTIME,
    OPTDRV_OVERTIME,
    START,
    edit_workbook,
    read_outputs,
)
from model.attendance.attendance_comparator import AttendanceComparator
from model.helper.app_data import resource_path
from model.helper.hris_templates import (
    DEFAULT_HRIS_SETTINGS,
    HRIS_ATTENDANCE,
    HRIS_OVERTIME,
    HRIS_TEMPLATE_NAME,
    ensure_hris_templates,
)
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime_optdrv.overtime_optdrv_comparator import OvertimeOptdrvComparator

# Each compare: (comparator, manual settings, manual file, HRIS file, HRIS type, output pattern, expected name)
COMPARES = {
    "attendance": (
        AttendanceComparator, MSC_ATTENDANCE, "attendance_msc.xlsx", "hris_attendance.xlsx",
        HRIS_ATTENDANCE, "* MSC * Attendance Comparison .xlsx", "attendance_compare_msc",
    ),
    "overtime": (
        OvertimeComparator, MSC_OVERTIME, "overtime_msc.xlsx", "hris_overtime.xlsx",
        HRIS_OVERTIME, "* MSC * Overtime Comparison .xlsx", "overtime_compare_msc",
    ),
    "overtime_optdrv": (
        OvertimeOptdrvComparator, OPTDRV_OVERTIME, "overtime_optdrv.xlsx", "hris_overtime_optdrv.xlsx",
        HRIS_OVERTIME, "* OPTDRV * Overtime Optdrv Comparison .xlsx", "overtime_optdrv_compare",
    ),
}


def run_compare(workdir, track, hris_settings):
    comparator, settings, manual, hris, _, pattern, _ = COMPARES[track]
    comparator().compare(settings, START, END, str(workdir / manual), str(workdir / hris), hris_settings)
    return read_outputs(workdir, pattern)


def expected(name):
    """The saved outputs, read directly: these tests never rewrite them."""
    return json.loads((EXPECTED / f"{name}.json").read_text())


def seeded_hris_settings(template_type):
    """The "HRIS" template of a type, as shipped in data/templates.json for new installs."""
    templates = json.loads(resource_path("data/templates.json").read_text(encoding="utf-8"))
    [settings] = [
        t["settings"] for t in templates
        if t["name"] == HRIS_TEMPLATE_NAME and t["template_type"] == template_type
    ]
    return settings


# --- the compares read the template ------------------------------------------------


@pytest.mark.parametrize("track", COMPARES)
def test_seeded_template_gives_todays_outputs(workdir, track):
    hris_type, name = COMPARES[track][4], COMPARES[track][6]
    settings = seeded_hris_settings(hris_type)
    assert settings == DEFAULT_HRIS_SETTINGS[hris_type]
    assert run_compare(workdir, track, settings) == expected(name)


@pytest.mark.parametrize("track", COMPARES)
def test_moved_columns_read_from_the_template(workdir, track):
    """An export with 2 extra columns in front and a title row on top: same result once the template matches."""
    hris_file, hris_type, name = COMPARES[track][3], COMPARES[track][4], COMPARES[track][6]

    def move(wb):
        for ws in wb.worksheets:
            ws.insert_cols(1, 2)
            ws.insert_rows(1)
            ws["A1"] = "Rekap HRIS"

    edit_workbook(workdir / hris_file, move)
    today = DEFAULT_HRIS_SETTINGS[hris_type]
    moved = {key: str(int(value) + (2 if key.endswith("_column") else 1)) for key, value in today.items()}

    assert run_compare(workdir, track, moved) == expected(name)


@pytest.mark.parametrize("value", ["", "abc", "0", "2.5"])
def test_bad_value_names_the_field(workdir, value):
    settings = dict(DEFAULT_HRIS_SETTINGS[HRIS_OVERTIME], first_date_column=value)
    with pytest.raises(ValueError, match=r"HRIS template \(hris_overtime\).*'First Date Column'"):
        run_compare(workdir, "overtime", settings)


# --- the start check -------------------------------------------------------------------


def write(path, data):
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


MANUAL = {"name": "MSC", "template_type": "attendance", "settings": {"employee_id_column": "2"}}


def test_start_check_adds_missing_templates_and_keeps_the_rest(tmp_path):
    path = write(tmp_path / "templates.json", [MANUAL])

    assert ensure_hris_templates(path) == [HRIS_ATTENDANCE, HRIS_OVERTIME]
    data = read(path)
    assert data[0] == MANUAL
    assert data[1:] == [
        {"name": HRIS_TEMPLATE_NAME, "template_type": t, "settings": DEFAULT_HRIS_SETTINGS[t]}
        for t in (HRIS_ATTENDANCE, HRIS_OVERTIME)
    ]

    # A second start adds nothing
    assert ensure_hris_templates(path) == []
    assert read(path) == data


def test_start_check_keeps_an_edited_template(tmp_path):
    edited = {
        "name": HRIS_TEMPLATE_NAME, "template_type": HRIS_OVERTIME,
        "settings": dict(DEFAULT_HRIS_SETTINGS[HRIS_OVERTIME], employee_id_column="4"),
    }
    path = write(tmp_path / "templates.json", [MANUAL, edited])

    assert ensure_hris_templates(path) == [HRIS_ATTENDANCE]
    data = read(path)
    assert data[:2] == [MANUAL, edited]
    assert [t["template_type"] for t in data] == ["attendance", HRIS_OVERTIME, HRIS_ATTENDANCE]


def test_start_check_leaves_an_unreadable_file_alone(tmp_path):
    path = tmp_path / "templates.json"
    path.write_text("[{", encoding="utf-8")

    assert ensure_hris_templates(path) == []
    assert path.read_text(encoding="utf-8") == "[{"
