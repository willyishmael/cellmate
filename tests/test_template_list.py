"""What the Templates tab lists and shows, and the hidden template_name setting being dropped."""

import json

from model.template_model import Template, TemplateUtils
from view_model.template_list import (
    duplicate_keys, group_templates, list_name, setting_label, setting_sections,
)


def t(name, template_type, **settings):
    return Template(name, template_type, settings)


TEMPLATES = [
    t("PLANT kws", "attendance"),       # 0
    t("LOG kws", "overtime"),           # 1
    t("HRIS", "hris_overtime"),         # 2
    t("GA kws", "attendance"),          # 3
    t("LOG kws", "overtime"),           # 4  duplicate of 1
    t("LOG kws", "attendance"),         # 5  same name, other type: not a duplicate
    t("OPTDRV kws", "overtime_optdrv"),  # 6
    t("HRIS", "hris_attendance"),       # 7
    t("Old", "something_else"),         # 8
]


# --- the list -----------------------------------------------------------------------------------


def test_groups_follow_the_type_order_and_keep_the_file_order_inside():
    assert group_templates(TEMPLATES) == [
        ("Attendance", [0, 3, 5]),
        ("Overtime", [1, 4]),
        ("OPTDRV Overtime", [6]),
        ("HRIS", [2, 7]),
        ("Other", [8]),
    ]


def test_search_ignores_case_and_leaves_out_empty_groups():
    assert group_templates(TEMPLATES, "  log ") == [("Attendance", [5]), ("Overtime", [1, 4])]
    assert group_templates(TEMPLATES, "nothing like it") == []


def test_duplicates_need_the_same_name_and_type():
    assert duplicate_keys(TEMPLATES) == {("LOG kws", "overtime")}


def test_hris_templates_show_their_kind():
    assert list_name(TEMPLATES[2]) == "HRIS (Overtime)"
    assert list_name(TEMPLATES[7]) == "HRIS (Attendance)"
    assert list_name(TEMPLATES[0]) == "PLANT kws"


# --- the settings card --------------------------------------------------------------------------


def test_labels_match_the_work_tabs():
    assert setting_label("employee_id_column") == "Employee ID Column"
    assert setting_label("data_start_row") == "Data Start Row"
    assert setting_label("time_off_only") == "Time Off Only"


def test_every_setting_lands_in_a_section():
    s = setting_sections({
        "company_codes": {"PM": False, "PTM": True, "TMP": True},
        "employee_id_column": "2",
        "data_start_row": "7",
        "sheet_names": "PTM, TMP ,",
        "ignore_list": "",
        "time_off_only": True,
        "new_setting": "x",
    })
    assert s.layout == [("Employee ID Column", "2"), ("Data Start Row", "7"), ("New Setting", "x")]
    assert s.company_codes == ["PTM", "TMP"]
    assert s.lists == [("Sheet Names", ["PTM", "TMP"]), ("Ignore List", [])]
    assert s.options == [("Time Off Only", True)]


def test_hris_settings_have_no_company_codes_section():
    s = setting_sections({"employee_id_column": "1", "first_date_column": "5"})
    assert s.company_codes is None
    assert s.layout == [("Employee ID Column", "1"), ("First Date Column", "5")]


# --- template_name ------------------------------------------------------------------------------


def test_template_name_is_dropped_on_load(tmp_path):
    path = tmp_path / "templates.json"
    path.write_text(json.dumps([
        {"name": "PROD kws", "template_type": "overtime",
         "settings": {"employee_id_column": "3", "template_name": "PLANT kws"}},
    ]))
    [template] = TemplateUtils.load_templates_from_file(str(path))
    assert template.settings == {"employee_id_column": "3"}

    TemplateUtils.save_templates_to_file(str(path), [template])
    assert "template_name" not in path.read_text()


def test_the_bundled_templates_have_no_template_name():
    from model.helper.app_data import resource_path
    assert "template_name" not in resource_path("data/templates.json").read_text()
