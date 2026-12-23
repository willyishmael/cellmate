"""Extract, Compare and Check Department clicked on the work tabs, offscreen, on the sample workbooks.

Each run goes through the real form, worker thread and message box, and its output must match
the same saved copy in tests/expected/ as the direct runs in the other tests.
"""

import time

import pytest
from PySide6.QtCore import QDate

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, OPTDRV_OVERTIME, START, read_outputs
from model.helper.hris_templates import DEFAULT_HRIS_SETTINGS


def template(name, template_type, settings):
    return {"name": name, "template_type": template_type,
            "settings": {k: v for k, v in settings.items() if k != "template_name"}}


TEMPLATES = [
    template("MSC", "attendance", MSC_ATTENDANCE),
    template("MSC", "overtime", MSC_OVERTIME),
    template("OPTDRV", "overtime_optdrv", OPTDRV_OVERTIME),
    *(template("HRIS", t, s) for t, s in DEFAULT_HRIS_SETTINGS.items()),
]

# tab, template, manual file, HRIS file, (output pattern, expected name) for Extract, then for Compare
TABS = {
    "attendance": ("MSC", "attendance_msc.xlsx", "hris_attendance.xlsx",
                   ("* MSC * Attendance .xlsx", "attendance_extract_msc"),
                   ("* MSC * Attendance Comparison .xlsx", "attendance_compare_msc")),
    "overtime": ("MSC", "overtime_msc.xlsx", "hris_overtime.xlsx",
                 ("* MSC * Overtime .xlsx", "overtime_extract_msc"),
                 ("* MSC * Overtime Comparison .xlsx", "overtime_compare_msc")),
    "overtime_optdrv": ("OPTDRV", "overtime_optdrv.xlsx", "hris_overtime_optdrv.xlsx",
                        ("* OPTDRV * Overtime Optdrv .xlsx", "overtime_optdrv_extract"),
                        ("* OPTDRV * Overtime Optdrv Comparison .xlsx", "overtime_optdrv_compare")),
}


@pytest.fixture
def messages(qapp, templates_file, tmp_path, monkeypatch):
    """Message boxes, recorded as (kind, text) instead of shown. Outputs go next to the report."""
    from model.helper import app_settings
    from ui.page import base_page, department_check_page
    monkeypatch.setattr(app_settings, "app_data_dir", lambda: tmp_path / "appdata")
    templates_file(TEMPLATES)
    recorded = []
    for module in (base_page, department_check_page):
        for kind in ("information", "warning", "critical"):
            monkeypatch.setattr(module.QMessageBox, kind,
                                staticmethod(lambda *args, kind=kind: recorded.append((kind, args[2]))))
    return recorded


def set_period(page):
    page.period_date_widget.start_date_picker.setDate(QDate.fromString(START, "yyyy-MM-dd"))
    page.period_date_widget.end_date_picker.setDate(QDate.fromString(END, "yyyy-MM-dd"))


def click_and_wait(qapp, button, messages):
    """Click a run button, wait for the worker to finish, and return its message box."""
    button.click()
    deadline = time.monotonic() + 60
    while not messages and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert len(messages) == 1, messages
    return messages.pop()


def last_run(page):
    """The log panel's last run: its heading, the line under it and its last line."""
    entries = page.log_panel.document.entries
    start = max(i for i, e in enumerate(entries) if e["type"] == "run")
    details = entries[start + 1]["text"] if entries[start + 1]["type"] == "details" else ""
    return entries[start]["title"], details, entries[-1]["text"].split(" · ")[0]


def make_page(track):
    if track == "attendance":
        from ui.page.attendance_page import AttendancePage as Page
    elif track == "overtime":
        from ui.page.overtime_page import OvertimePage as Page
    else:
        from ui.page.overtime_optdrv_page import OvertimeOptDrvPage as Page
    from view_model.template_view_model import TemplateViewModel
    return Page(TemplateViewModel())


@pytest.mark.parametrize("track", TABS)
def test_extract_and_compare_buttons(track, qapp, messages, workdir, check_expected):
    name, manual, hris, extract, compare = TABS[track]
    page = make_page(track)
    dropdown = page.template_bar.template_dropdown
    dropdown.setCurrentIndex(dropdown.findText(name))
    page.manual_slot.set_file(str(workdir / manual))
    set_period(page)

    assert click_and_wait(qapp, page.btn_extract, messages) == (
        "information", "Data extraction completed successfully.")
    check_expected(extract[1], read_outputs(workdir, extract[0]))
    period = f"{START} to {END}"
    assert last_run(page) == (f"{page.page_title} · Extract", f"{manual} · {period} · template {name}", "Done")

    page.hris_slot.set_file(str(workdir / hris))
    assert click_and_wait(qapp, page.btn_compare, messages) == (
        "information", "Data comparison completed successfully.")
    check_expected(compare[1], read_outputs(workdir, compare[0]))
    assert last_run(page) == (f"{page.page_title} · Compare",
                              f"{manual} · {hris} · {period} · template {name}", "Done")


def test_check_department_button(qapp, messages, workdir, check_expected):
    from openpyxl import load_workbook
    from ui.page.department_check_page import DepartmentCheckPage
    from view_model.template_view_model import TemplateViewModel
    page = DepartmentCheckPage(TemplateViewModel())
    for key in ("attendance", "overtime"):
        page.dropdowns[key].setCurrentIndex(page.dropdowns[key].findText("MSC"))
    page.attendance_slot.set_file(str(workdir / "attendance_msc.xlsx"))
    page.overtime_slot.set_file(str(workdir / "overtime_msc.xlsx"))
    page.hris_slot.set_file(str(workdir / "hris_overtime.xlsx"))
    set_period(page)

    assert click_and_wait(qapp, page.btn_check, messages) == (
        "information", "Department check completed successfully.")
    assert last_run(page) == (
        "Department Check",
        f"attendance_msc.xlsx · overtime_msc.xlsx · hris_overtime.xlsx · {START} to {END}", "Done")
    [path] = workdir.glob("* Department Check .xlsx")
    wb = load_workbook(path)
    check_expected("department_check_msc", {
        f"{path.name} / {ws.title}": [list(r) for r in ws.iter_rows(values_only=True)] for ws in wb})
