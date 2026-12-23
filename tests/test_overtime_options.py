"""The overtime template options: checkboxes on the Overtime tab, saved in the template,
and shown on the Templates tab. A template without an option works as before the option.

The two check options are also used by the Department Check, which reads the same template.
"""

import json
import logging
from datetime import time

import pytest

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, START, edit_workbook
from model.data_class.settings import OVERTIME_OPTIONS
from model.department_check.department_checker import DepartmentChecker
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime.overtime_extractor import OvertimeExtractor
from view_model.template_list import setting_sections

SETTINGS = {k: v for k, v in MSC_OVERTIME.items() if k != "template_name"}


@pytest.fixture
def page(qapp, templates_file, monkeypatch):
    """The Overtime tab with templates OLD (no options) and OFF (every option unticked)."""
    from ui.page import base_page
    from ui.page.overtime_page import OvertimePage
    from view_model.template_view_model import TemplateViewModel
    path = templates_file([
        {"name": "OLD", "template_type": "overtime", "settings": SETTINGS},
        {"name": "OFF", "template_type": "overtime",
         "settings": {**SETTINGS, **{k: False for k in OVERTIME_OPTIONS}}},
    ])
    monkeypatch.setattr(base_page.QMessageBox, "question", staticmethod(lambda *a: base_page.QMessageBox.Yes))
    page = OvertimePage(TemplateViewModel())
    page.templates_path = path
    return page


def select(page, name):
    dropdown = page.template_bar.template_dropdown
    dropdown.setCurrentIndex(dropdown.findText(name))


def ticked(page):
    return {key: box.isChecked() for key, box in page.option_checkboxes.items()}


def test_the_checkboxes_are_labelled_in_words(page):
    assert [box.text() for box in page.option_checkboxes.values()] == [
        "Empty notes use the row above",
        "Check hours against start and finish",
        "Check overtime against shift hours",
    ]


def test_a_template_without_the_options_has_them_ticked(page):
    select(page, "OFF")
    select(page, "OLD")
    assert ticked(page) == OVERTIME_OPTIONS


def test_a_template_with_the_options_unticked_loads_them(page):
    select(page, "OFF")
    assert ticked(page) == {k: False for k in OVERTIME_OPTIONS}


def test_no_template_has_them_ticked(page):
    select(page, "OFF")
    select(page, "Select Template")
    assert ticked(page) == OVERTIME_OPTIONS


def test_save_stores_the_options(page):
    select(page, "OLD")
    page.option_checkboxes["empty_notes_use_the_row_above"].setChecked(False)
    page.on_save_template()
    saved = {t["name"]: t["settings"] for t in json.loads(page.templates_path.read_text())}
    assert saved["OLD"]["empty_notes_use_the_row_above"] is False


def test_the_run_uses_the_options(page):
    select(page, "OFF")
    assert page.run_settings()["empty_notes_use_the_row_above"] is False


def test_the_templates_tab_shows_the_options(page):
    # A template without them shows the values Cellmate uses
    assert ("Empty Notes Use The Row Above", True) in setting_sections(SETTINGS, "overtime").options
    off = setting_sections({**SETTINGS, "empty_notes_use_the_row_above": False}, "overtime")
    assert ("Empty Notes Use The Row Above", False) in off.options
    # Other types don't get them
    assert setting_sections(SETTINGS, "attendance").options == []


# --- "Check hours against start and finish" and "Check overtime against shift hours" ---------

ROW_21 = 'Overtime report (sheet "PTM"), row 21, OBI-90080825 KARYAWAN 08, 2026-12-03: '
ROW_23 = 'Overtime report (sheet "PTM"), row 23, OBI-90090626 KARYAWAN 09, 2026-12-02: '
HOURS_23 = ROW_23 + "18:00 to 22:00 is 4 hours, but column J says 3(X2)"  # in the sample
TOTAL_25 = "total in column K is 4, but 3(X2) makes 6"                    # in the sample, row 25
INSIDE_21 = ROW_21 + ("overtime 16:00 to 22:00 overlaps the SIANG shift (07:00 to 18:00, break 12:00 to 13:00) "
                      "from 16:00 to 18:00")


def run_extract(workdir, settings):
    OvertimeExtractor().extract(settings, START, END, str(workdir / "overtime_msc.xlsx"))


def run_compare(workdir, settings):
    OvertimeComparator().compare(settings, START, END, str(workdir / "overtime_msc.xlsx"),
                                 str(workdir / "hris_overtime.xlsx"))


def run_department_check(workdir, settings):
    DepartmentChecker().check(MSC_ATTENDANCE, settings, None, START, END, str(workdir / "attendance_msc.xlsx"),
                              str(workdir / "overtime_msc.xlsx"), None, str(workdir / "hris_overtime.xlsx"))


@pytest.fixture(params=[run_extract, run_compare, run_department_check],
                ids=["extract", "compare", "department check"])
def warnings(request, workdir, caplog):
    """warnings(settings): run with settings and return the overtime check's warnings."""
    def run(settings):
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="model.base_processor"):
            request.param(workdir, settings)
        return [r.getMessage() for r in caplog.records if r.name == "model.base_processor"]
    return run


def set_row_21(workdir, **cells):
    """KARYAWAN 08's row (PTM row 21): shift G, start H, finish I, hours J, total K."""
    columns = {"shift": "G", "start": "H", "finish": "I", "hours": "J", "total": "K"}
    def edit(wb):
        for key, value in cells.items():
            wb["PTM"][f"{columns[key]}21"] = value
    edit_workbook(workdir / "overtime_msc.xlsx", edit)


def test_hours_check_ticked_or_missing(workdir, warnings):
    assert HOURS_23 in warnings(MSC_OVERTIME)
    assert HOURS_23 in warnings({**MSC_OVERTIME, "check_hours_against_start_and_finish": True})


def test_hours_check_unticked(workdir, warnings):
    found = warnings({**MSC_OVERTIME, "check_hours_against_start_and_finish": False})
    assert HOURS_23 not in found
    assert any(TOTAL_25 in w for w in found)  # the other checks stay


def test_hours_check_unticked_still_warns_an_unreadable_time(workdir, warnings):
    set_row_21(workdir, start="jam 6")
    found = warnings({**MSC_OVERTIME, "check_hours_against_start_and_finish": False})
    assert ROW_21 + 'the time "jam 6" in column H can\'t be read' in found


def test_shift_check_ticked_or_missing(workdir, warnings):
    set_row_21(workdir, start=time(16, 0), hours="6(X2)", total=12)
    assert INSIDE_21 in warnings(MSC_OVERTIME)
    assert INSIDE_21 in warnings({**MSC_OVERTIME, "check_overtime_against_shift_hours": True})


def test_shift_check_unticked(workdir, warnings):
    set_row_21(workdir, start=time(16, 0), hours="6(X2)", total=12)
    found = warnings({**MSC_OVERTIME, "check_overtime_against_shift_hours": False})
    assert INSIDE_21 not in found
    assert HOURS_23 in found  # the other checks stay


def test_shift_check_unticked_still_warns_an_unknown_shift(workdir, warnings):
    set_row_21(workdir, shift="SORE")
    found = warnings({**MSC_OVERTIME, "check_overtime_against_shift_hours": False})
    assert any(w.startswith(ROW_21 + 'shift "SORE" isn\'t one Cellmate knows') for w in found)
