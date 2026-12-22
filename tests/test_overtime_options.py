"""The overtime template options: checkboxes on the Overtime tab, saved in the template,
and shown on the Templates tab. A template without an option works as before the option."""

import json

import pytest

from conftest import MSC_OVERTIME
from model.data_class.settings import OVERTIME_OPTIONS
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
    labels = [box.text() for box in page.option_checkboxes.values()]
    assert "Empty notes use the row above" in labels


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
