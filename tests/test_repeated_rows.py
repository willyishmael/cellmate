"""Warnings for rows of the Attendance and OPTDRV reports that repeat an employee, or share an ID or
a name with another row. These reports have one row per employee.

The sample's attendance sheet MSC has KARYAWAN 01 (row 5, on the ignore list), KARYAWAN 02 (row 6)
and KARYAWAN 03 (row 7). The OPTDRV report has DRIVER 01 and 02 in REKAP DRV rows 4 and 5, and
OPERATOR 01 in REKAP OPR row 4. The tests change those rows' IDs and names.
"""

import logging

import pytest

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, OPTDRV_OVERTIME, START, edit_workbook
from model.attendance.attendance_comparator import AttendanceComparator
from model.attendance.attendance_extractor import AttendanceExtractor
from model.department_check.department_checker import DepartmentChecker
from model.helper.log_parts import of
from model.overtime_optdrv.overtime_optdrv_comparator import OvertimeOptdrvComparator
from model.overtime_optdrv.overtime_optdrv_extractor import OvertimeOptdrvExtractor

K02, K03 = "OBI-90021223", "OBI-90030626"
D01 = "OBI-93010125"
ATTENDANCE_TWICE = "has two rows. Extract copies both; Compare uses the first on a day both fill."
OPTDRV_TWICE = "has two rows. Extract copies both; Compare adds their hours on the same day."


def set_row(workdir, file, sheet, row, id_col, name_col, emp_id=None, name=None):
    def edit(wb):
        if emp_id is not None:
            wb[sheet].cell(row, id_col).value = emp_id
        if name is not None:
            wb[sheet].cell(row, name_col).value = name
    edit_workbook(workdir / file, edit)


def set_attendance(workdir, row, emp_id=None, name=None):
    set_row(workdir, "attendance_msc.xlsx", "MSC", row, 2, 3, emp_id, name)


def set_optdrv(workdir, sheet, row, emp_id=None, name=None):
    set_row(workdir, "overtime_optdrv.xlsx", sheet, row, 3, 2, emp_id, name)


ATTENDANCE_RUNS = {
    "extract": lambda w: AttendanceExtractor().extract(MSC_ATTENDANCE, START, END, str(w / "attendance_msc.xlsx")),
    "compare": lambda w: AttendanceComparator().compare(
        MSC_ATTENDANCE, START, END, str(w / "attendance_msc.xlsx"), str(w / "hris_attendance.xlsx")),
    "department": lambda w: DepartmentChecker().check(
        MSC_ATTENDANCE, MSC_OVERTIME, None, START, END, str(w / "attendance_msc.xlsx"),
        str(w / "overtime_msc.xlsx"), None, str(w / "hris_overtime.xlsx")),
}
OPTDRV_RUNS = {
    "extract": lambda w: OvertimeOptdrvExtractor().extract(OPTDRV_OVERTIME, START, END, str(w / "overtime_optdrv.xlsx")),
    "compare": lambda w: OvertimeOptdrvComparator().compare(
        OPTDRV_OVERTIME, START, END, str(w / "overtime_optdrv.xlsx"), str(w / "hris_overtime_optdrv.xlsx")),
    "department": lambda w: DepartmentChecker().check(
        MSC_ATTENDANCE, None, OPTDRV_OVERTIME, START, END, str(w / "attendance_msc.xlsx"),
        None, str(w / "overtime_optdrv.xlsx"), str(w / "hris_overtime.xlsx")),
}


def repeated(caplog, report):
    """The repeated-employee warnings about one report."""
    words = ("has two rows", "in one and")
    return [r.getMessage() for r in caplog.records
            if r.levelno == logging.WARNING and r.getMessage().startswith(report)
            and any(w in r.getMessage() for w in words)]


def run(job, workdir, caplog, report):
    with caplog.at_level(logging.INFO):
        job(workdir)
    return repeated(caplog, report)


@pytest.mark.parametrize("name", ATTENDANCE_RUNS)
def test_attendance_sample_has_no_repeated_rows(name, workdir, caplog):
    assert run(ATTENDANCE_RUNS[name], workdir, caplog, "Attendance report") == []


@pytest.mark.parametrize("name", OPTDRV_RUNS)
def test_optdrv_sample_has_no_repeated_rows(name, workdir, caplog):
    assert run(OPTDRV_RUNS[name], workdir, caplog, "OPTDRV Overtime report") == []


@pytest.mark.parametrize("name", ATTENDANCE_RUNS)
def test_attendance_same_employee_twice_in_one_sheet(name, workdir, caplog):
    set_attendance(workdir, 7, K02, "KARYAWAN 02")
    assert run(ATTENDANCE_RUNS[name], workdir, caplog, "Attendance report") == [
        f'Attendance report (sheet "MSC"), rows 6 and 7: {K02} KARYAWAN 02 {ATTENDANCE_TWICE}']


@pytest.mark.parametrize("name", OPTDRV_RUNS)
def test_optdrv_same_employee_twice_in_one_sheet(name, workdir, caplog):
    set_optdrv(workdir, "REKAP DRV", 5, D01, "DRIVER 01")
    assert run(OPTDRV_RUNS[name], workdir, caplog, "OPTDRV Overtime report") == [
        f'OPTDRV Overtime report (sheet "REKAP DRV"), rows 4 and 5: {D01} DRIVER 01 {OPTDRV_TWICE}']


def test_same_id_with_another_name(workdir, caplog):
    set_attendance(workdir, 7, K02)  # KARYAWAN 03's row, with KARYAWAN 02's ID
    assert run(ATTENDANCE_RUNS["extract"], workdir, caplog, "Attendance report") == [
        f'Attendance report (sheet "MSC"), rows 6 and 7: {K02} is KARYAWAN 02 in one and KARYAWAN 03 in the other.']


def test_same_name_with_another_id(workdir, caplog):
    set_attendance(workdir, 7, name="KARYAWAN 02")
    assert run(ATTENDANCE_RUNS["compare"], workdir, caplog, "Attendance report") == [
        f'Attendance report (sheet "MSC"), rows 6 and 7: KARYAWAN 02 has ID {K02} in one and {K03} in the other.']


def test_same_employee_in_two_sheets_isnt_warned(workdir, caplog):
    set_optdrv(workdir, "REKAP OPR", 4, D01, "DRIVER 01")
    assert run(OPTDRV_RUNS["compare"], workdir, caplog, "OPTDRV Overtime report") == []


def test_same_id_with_another_name_across_sheets(workdir, caplog):
    set_optdrv(workdir, "REKAP OPR", 4, D01)  # OPERATOR 01, with DRIVER 01's ID
    assert run(OPTDRV_RUNS["extract"], workdir, caplog, "OPTDRV Overtime report") == [
        f'OPTDRV Overtime report, sheet "REKAP DRV" row 4 and sheet "REKAP OPR" row 4: '
        f'{D01} is DRIVER 01 in one and OPERATOR 01 in the other.']


def test_ignored_ids_arent_checked(workdir, caplog):
    set_attendance(workdir, 6, "OBI-90010124", "KARYAWAN 01")  # the ignored ID of row 5, twice
    assert run(ATTENDANCE_RUNS["extract"], workdir, caplog, "Attendance report") == []


def test_rows_without_an_id_arent_checked(workdir, caplog):
    set_attendance(workdir, 6, "", "KARYAWAN 03")  # no ID, KARYAWAN 03's name
    assert run(ATTENDANCE_RUNS["extract"], workdir, caplog, "Attendance report") == []


def test_log_panel_parts(workdir, caplog):
    set_optdrv(workdir, "REKAP DRV", 5, D01, "DRIVER 01")  # DRIVER 01 twice in REKAP DRV
    set_optdrv(workdir, "REKAP OPR", 5, D01)  # OPERATOR 02, with DRIVER 01's ID
    with caplog.at_level(logging.INFO):
        OPTDRV_RUNS["extract"](workdir)
    found = repeated(caplog, "OPTDRV Overtime report")
    parts = [of(r) for r in caplog.records if r.getMessage() in found]
    assert parts == [
        {"kind": "row", "sheet": "REKAP DRV", "rows": "Rows 4, 5", "id": D01, "name": "DRIVER 01", "date": "",
         "text": OPTDRV_TWICE},
        {"kind": "row", "sheet": "REKAP OPR", "rows": "Row 5", "id": D01, "name": "", "date": "",
         "text": 'is DRIVER 01 in one and OPERATOR 02 in the other. (The other row is in sheet "REKAP DRV", row 4.)'},
    ]


@pytest.mark.parametrize("make, call", [
    (AttendanceExtractor, lambda p, w: p.extract(MSC_ATTENDANCE, START, END, str(w / "attendance_msc.xlsx"))),
    (AttendanceComparator, lambda p, w: p.compare(
        MSC_ATTENDANCE, START, END, str(w / "attendance_msc.xlsx"), str(w / "hris_attendance.xlsx"))),
    (OvertimeOptdrvExtractor, lambda p, w: p.extract(OPTDRV_OVERTIME, START, END, str(w / "overtime_optdrv.xlsx"))),
    (OvertimeOptdrvComparator, lambda p, w: p.compare(
        OPTDRV_OVERTIME, START, END, str(w / "overtime_optdrv.xlsx"), str(w / "hris_overtime_optdrv.xlsx"))),
], ids=["attendance extract", "attendance compare", "optdrv extract", "optdrv compare"])
def test_a_second_run_starts_afresh(make, call, workdir, caplog):
    """The app keeps one extractor and comparator per page, so each run must forget the last one's rows."""
    processor = make()
    call(processor, workdir)
    with caplog.at_level(logging.INFO):
        call(processor, workdir)
    assert repeated(caplog, "Attendance report") + repeated(caplog, "OPTDRV Overtime report") == []
