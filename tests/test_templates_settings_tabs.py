"""The Templates and Settings tabs, and Save on a work tab, driven offscreen on a temporary templates file."""

import json

import pytest
from PySide6.QtCore import QDate

from conftest import END, MSC_ATTENDANCE, START

ALL = {"PM": True, "PTM": True, "TMP": True}
TEMPLATES = [
    {"name": "PLANT kws", "template_type": "attendance",
     "settings": {"company_codes": ALL, "employee_id_column": "2", "data_start_row": "7",
                  "sheet_names": "NOV, DES", "time_off_only": False}},
    {"name": "LOG kws", "template_type": "overtime", "settings": {"employee_id_column": "3", "sheet_names": "PTM, TMP"}},
    {"name": "GA kws", "template_type": "overtime", "settings": {"employee_id_column": "3", "data_start_row": "10"}},
    {"name": "LOG kws", "template_type": "overtime", "settings": {"employee_id_column": "3", "sheet_names": "TMP, PTM"}},
    {"name": "HRIS", "template_type": "hris_attendance", "settings": {"employee_id_column": "1", "first_date_column": "5"}},
]


@pytest.fixture
def page(qapp, templates_file, monkeypatch):
    """A Templates tab on TEMPLATES. Message boxes are recorded in page.messages instead of shown."""
    from ui.page import template_page
    path = templates_file(TEMPLATES)
    messages = []
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(template_page.QMessageBox, kind,
                            staticmethod(lambda *args, kind=kind: messages.append((kind, args[2]))))
    p = template_page.TemplatePage(template_page.TemplateViewModel())
    p.messages, p.path = messages, path
    return p


def rows(page):
    """The list as text: group headings, then their templates indented."""
    out = []
    for i in range(page.tree.topLevelItemCount()):
        group = page.tree.topLevelItem(i)
        out.append(group.text(0))
        out += ["  " + group.child(j).text(0) for j in range(group.childCount())]
    return out


def select(page, text):
    """Click the list item whose text starts with text (the first match)."""
    for i in range(page.tree.topLevelItemCount()):
        group = page.tree.topLevelItem(i)
        for j in range(group.childCount()):
            if group.child(j).text(0).startswith(text):
                page.tree.setCurrentItem(group.child(j))
                return
    raise AssertionError(f"{text} is not in the list")


def saved(page):
    return json.loads(page.path.read_text())


# --- Templates tab: the list ---------------------------------------------------------------------


def test_list_is_grouped_with_counts_and_duplicates_marked(page):
    assert page.count_label.text() == "5 templates. Pick one to see its settings."
    assert rows(page) == [
        "ATTENDANCE  ·  1", "  PLANT kws",
        "OVERTIME  ·  3", "  LOG kws    ⚠ duplicate", "  GA kws", "  LOG kws    ⚠ duplicate",
        "HRIS  ·  1", "  HRIS (Attendance)",
    ]


def test_search_filters_the_list(page):
    page.search.setText("ga")
    assert rows(page) == ["OVERTIME  ·  1", "  GA kws"]
    page.search.setText("zzz")
    assert rows(page) == ["No templates match."]


def test_nothing_selected_shows_a_hint(page):
    assert not page.empty_label.isHidden()
    assert page.btn_edit.isHidden() and page.btn_delete.isHidden()
    assert page.divider.isHidden()


def test_selected_template_shows_its_settings(page):
    select(page, "PLANT kws")
    assert page.empty_label.isHidden()
    assert page.name_label.text() == "PLANT kws"
    assert page.type_badge.text() == "Attendance"
    texts = [w.text() for w in page.details.findChildren(type(page.name_label))]
    for expected in ("LAYOUT", "Employee ID Column", "2", "Data Start Row", "7",
                     "COMPANY CODES", "✓ PM", "SHEET NAMES", "NOV", "DES", "OPTIONS"):
        assert expected in texts
    assert "Time Off Only: <b>No</b>" in texts


# --- Templates tab: actions -----------------------------------------------------------------------


def test_edit_saves_and_keeps_the_selection(page, monkeypatch):
    from ui.page import template_page

    def edit(parent, title, label, text):
        data = json.loads(text)
        data["settings"]["data_start_row"] = "11"
        return json.dumps(data), True
    monkeypatch.setattr(template_page.QInputDialog, "getMultiLineText", staticmethod(edit))
    select(page, "GA kws")
    page.btn_edit.click()
    assert saved(page)[2]["settings"]["data_start_row"] == "11"
    assert page.name_label.text() == "GA kws"


def test_edit_with_broken_json_changes_nothing(page, monkeypatch):
    from ui.page import template_page
    monkeypatch.setattr(template_page.QInputDialog, "getMultiLineText",
                        staticmethod(lambda *args: ("{broken", True)))
    before = page.path.read_text()
    select(page, "GA kws")
    page.btn_edit.click()
    assert page.path.read_text() == before
    assert page.messages[0][0] == "critical"


@pytest.mark.parametrize("answer, left", [("Yes", 4), ("No", 5)])
def test_delete_asks_first(page, monkeypatch, answer, left):
    from ui.page import template_page
    QMessageBox = template_page.QMessageBox
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *args: getattr(QMessageBox, answer)))
    select(page, "GA kws")
    page.btn_delete.click()
    assert len(saved(page)) == left


def test_delete_selects_the_next_template_and_clears_the_duplicate_mark(page, monkeypatch):
    from ui.page import template_page
    monkeypatch.setattr(template_page.QMessageBox, "question",
                        staticmethod(lambda *args: template_page.QMessageBox.Yes))
    select(page, "LOG kws")
    page.btn_delete.click()
    assert [t["name"] for t in saved(page)] == ["PLANT kws", "GA kws", "LOG kws", "HRIS"]
    assert not any("duplicate" in r for r in rows(page))
    assert page.name_label.text() == "GA kws"


def test_export_then_import(page, monkeypatch, tmp_path):
    from ui.page import template_page
    exported = tmp_path / "export.json"
    monkeypatch.setattr(template_page.QFileDialog, "getSaveFileName", staticmethod(lambda *args: (str(exported), "")))
    monkeypatch.setattr(template_page.QFileDialog, "getOpenFileName", staticmethod(lambda *args: (str(exported), "")))
    page.btn_export.click()
    assert len(json.loads(exported.read_text())) == 5

    page.vm.delete_template({"name": "GA kws", "template_type": "overtime"})
    assert len(saved(page)) == 4
    page.btn_import.click()
    assert len(saved(page)) == 5
    assert page.count_label.text().startswith("5 templates")


def test_half_width_narrows_the_list_and_uses_one_column(page, qapp):
    select(page, "PLANT kws")
    page.resize(1100, 700)
    page.show()
    qapp.processEvents()
    grid = page.details_layout.itemAt(1).layout()
    assert page.list_card.width() == 330 and grid.itemAtPosition(0, 2) is not None

    page.resize(836, 700)
    qapp.processEvents()
    grid = page.details_layout.itemAt(1).layout()
    assert page.list_card.width() == 250 and grid.itemAtPosition(0, 2) is None
    page.close()


# --- Save on a work tab, and the template name in output file names ----------------------------------


@pytest.fixture
def attendance_page(qapp, templates_file, tmp_path, monkeypatch):
    """The Attendance tab with one template, "MSC test", whose file still holds an old template_name."""
    from model.helper import app_settings
    from ui.page import attendance_page as module
    monkeypatch.setattr(app_settings, "app_data_dir", lambda: tmp_path / "appdata")  # save next to the report
    path = templates_file([{"name": "MSC test", "template_type": "attendance",
                            "settings": dict(MSC_ATTENDANCE, template_name="PLANT kws")}])
    page = module.AttendancePage(module.TemplateViewModel())
    dropdown = page.template_bar.template_dropdown
    dropdown.setCurrentIndex(dropdown.findText("MSC test"))
    page.path = path
    return page


def test_save_does_not_store_the_template_name(attendance_page, monkeypatch):
    from ui.page import base_page
    monkeypatch.setattr(base_page.QMessageBox, "question", staticmethod(lambda *args: base_page.QMessageBox.Yes))
    assert "template_name" in attendance_page.path.read_text()  # the old copy
    attendance_page.on_save_template()
    [template] = json.loads(attendance_page.path.read_text())
    assert template["name"] == "MSC test"
    assert "template_name" not in template["settings"]


def test_output_file_names_use_the_selected_template(attendance_page, workdir, monkeypatch):
    page = attendance_page
    monkeypatch.setattr(page, "_run", lambda message, action, job, *args, **kw: job(*args))  # run now, no thread
    page.manual_slot.set_file(str(workdir / "attendance_msc.xlsx"))
    page.period_date_widget.start_date_picker.setDate(QDate.fromString(START, "yyyy-MM-dd"))
    page.period_date_widget.end_date_picker.setDate(QDate.fromString(END, "yyyy-MM-dd"))
    page.on_extract()
    outputs = sorted(f.name for f in workdir.glob(f"{START} to {END} *.xlsx"))
    assert outputs and all(" MSC test " in name for name in outputs)
    assert not any("PLANT" in name for name in outputs)


# --- Settings tab ---------------------------------------------------------------------------------------


@pytest.fixture
def settings_page(qapp, tmp_path, monkeypatch):
    from model.helper import app_settings
    from ui.page.settings_page import SettingsPage
    monkeypatch.setattr(app_settings, "app_data_dir", lambda: tmp_path / "appdata")
    return SettingsPage()  # not shown, so the update check doesn't run


@pytest.mark.parametrize("status, badge, link", [
    ("current", "✓ Up to date", False),
    ("update", "Update available: 9.9.9", True),
    ("ahead", "Ahead of the latest release (9.9.9)", False),
])
def test_update_status_badge(settings_page, status, badge, link):
    settings_page._on_update_result(status, "9.9.9", "https://example.com/release")
    assert settings_page.update_badge.text() == badge
    assert settings_page.update_link.isHidden() is not link


def test_failed_update_check_keeps_the_reason_in_the_tooltip(settings_page):
    settings_page._on_update_error("timed out")
    assert settings_page.update_badge.text() == "Update check failed"
    assert settings_page.update_badge.toolTip() == "timed out"


def test_copy_path(settings_page, qapp):
    settings_page.btn_copy_path.click()
    assert qapp.clipboard().text() == settings_page.templates_path.path()
    assert settings_page.btn_copy_path.text() == "Copied"


def test_columns_switch_with_the_width(qapp):
    from PySide6.QtWidgets import QLabel
    from ui.widget.card import Columns
    columns = Columns([QLabel("left")], [QLabel("right")])
    columns.resize(1100, 400)
    columns.show()
    qapp.processEvents()
    assert columns.narrow is False
    columns.resize(836, 400)
    qapp.processEvents()
    assert columns.narrow is True
    columns.close()
