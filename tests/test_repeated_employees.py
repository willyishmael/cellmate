"""Warnings for overtime report blocks that repeat an employee, or share an ID or a name with another block.

The sample's TMP sheet starts with blocks for KARYAWAN 04 (row 9) and KARYAWAN 05 (row 12);
PTM starts with KARYAWAN 03 (row 9). The tests change those blocks' IDs and names.
"""

import logging

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, START, edit_workbook
from model.department_check.department_checker import DepartmentChecker
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime.overtime_extractor import OvertimeExtractor

K04 = "OBI-90040326"
K05 = "OBI-90050325"


def set_block(workdir, sheet, row, emp_id=None, name=None):
    """Change the ID and/or name in the first row of a block."""
    def edit(wb):
        if emp_id is not None:
            wb[sheet].cell(row, 3).value = emp_id
        if name is not None:
            wb[sheet].cell(row, 4).value = name
    edit_workbook(workdir / "overtime_msc.xlsx", edit)


def repeated(caplog):
    words = ("has two blocks", "in one and")
    return [r.getMessage() for r in caplog.records
            if r.levelno == logging.WARNING and any(w in r.getMessage() for w in words)]


def extract(workdir, caplog):
    with caplog.at_level(logging.INFO):
        OvertimeExtractor().extract(MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"))
    return repeated(caplog)


def test_sample_has_no_repeated_employees(workdir, caplog):
    assert extract(workdir, caplog) == []


def test_same_employee_twice_in_one_sheet(workdir, caplog):
    set_block(workdir, "TMP", 12, K04, "KARYAWAN 04")
    assert extract(workdir, caplog) == [
        f'Overtime report (sheet "TMP"), rows 9 and 12: {K04} KARYAWAN 04 has two blocks. '
        "Their hours on the same day are added together."
    ]


def test_capitals_and_spaces_dont_make_a_different_name(workdir, caplog):
    set_block(workdir, "TMP", 12, K04, "karyawan  04 ")
    assert extract(workdir, caplog) == [
        f'Overtime report (sheet "TMP"), rows 9 and 12: {K04} karyawan  04 has two blocks. '
        "Their hours on the same day are added together."
    ]


def test_same_id_with_another_name(workdir, caplog):
    set_block(workdir, "TMP", 12, emp_id=K04)
    assert extract(workdir, caplog) == [
        f'Overtime report (sheet "TMP"), rows 9 and 12: {K04} is KARYAWAN 04 in one and KARYAWAN 05 in the other.'
    ]


def test_same_name_with_another_id(workdir, caplog):
    set_block(workdir, "TMP", 12, name="KARYAWAN 04")
    assert extract(workdir, caplog) == [
        f'Overtime report (sheet "TMP"), rows 9 and 12: KARYAWAN 04 has ID {K04} in one and {K05} in the other.'
    ]


def test_three_blocks_warn_each_repeat_once(workdir, caplog):
    set_block(workdir, "TMP", 12, K04, "KARYAWAN 04")
    set_block(workdir, "TMP", 16, K04, "KARYAWAN 04")
    assert [m.split(":")[0] for m in extract(workdir, caplog)] == [
        'Overtime report (sheet "TMP"), rows 9 and 12',
        'Overtime report (sheet "TMP"), rows 9 and 16',
    ]


def test_same_employee_in_two_sheets_is_expected(workdir, caplog):
    set_block(workdir, "PTM", 9, K04, "KARYAWAN 04")
    assert extract(workdir, caplog) == []


def test_mismatch_across_sheets(workdir, caplog):
    set_block(workdir, "PTM", 9, emp_id=K04)  # still named KARYAWAN 03
    assert extract(workdir, caplog) == [
        f'Overtime report, sheet "TMP" row 9 and sheet "PTM" row 9: {K04} is KARYAWAN 04 in one '
        "and KARYAWAN 03 in the other."
    ]


def test_compare_and_department_check_warn_too(workdir, caplog):
    set_block(workdir, "TMP", 12, K04, "KARYAWAN 04")
    expected = [f'Overtime report (sheet "TMP"), rows 9 and 12: {K04} KARYAWAN 04 has two blocks. '
                "Their hours on the same day are added together."]
    with caplog.at_level(logging.INFO):
        OvertimeComparator().compare(
            MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"), str(workdir / "hris_overtime.xlsx"))
    assert repeated(caplog) == expected
    caplog.clear()
    with caplog.at_level(logging.INFO):
        DepartmentChecker().check(
            MSC_ATTENDANCE, MSC_OVERTIME, None, START, END, str(workdir / "attendance_msc.xlsx"),
            str(workdir / "overtime_msc.xlsx"), None, str(workdir / "hris_overtime.xlsx"))
    assert repeated(caplog) == expected

