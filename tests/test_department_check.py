"""Department check on the MSC sample workbooks, with extra cases planted in copies."""

import logging

from openpyxl import load_workbook

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, OPTDRV_OVERTIME, START, edit_workbook, read_outputs
from model.department_check.department_checker import NOTHING, SHEET_OVERTIME, DepartmentChecker

KARYAWAN_01 = "OBI-90010124"  # in the attendance report only, and on the MSC ignore list
KARYAWAN_12 = "OBI-91120325"
KARYAWAN_16 = "OBI-91160125"  # in the attendance and overtime reports, not in HRIS
KARYAWAN_17 = "OBI-91170625"


def check(workdir, attendance=MSC_ATTENDANCE, overtime=True, optdrv=False, header=False):
    """Run the check on the MSC files and return {sheet title: rows}, without the header row unless asked."""
    path = DepartmentChecker().check(
        attendance,
        MSC_OVERTIME if overtime else None,
        OPTDRV_OVERTIME if optdrv else None,
        START, END,
        str(workdir / "attendance_msc.xlsx"),
        str(workdir / "overtime_msc.xlsx") if overtime else None,
        str(workdir / "overtime_optdrv.xlsx") if optdrv else None,
        str(workdir / "hris_overtime.xlsx"),
    )
    assert path.name == "2026-11-26 to 2026-12-25 MSC Department Check .xlsx"
    wb = load_workbook(path)
    assert wb.sheetnames == [SHEET_OVERTIME]
    first = 1 if header else 2
    return {ws.title: [list(r) for r in ws.iter_rows(min_row=first, values_only=True)] for ws in wb}


def ids(rows, column):
    return [r[column] for r in rows]


def set_hris_hours(workdir, emp_id, day, hours):
    """Change an employee's overtime on one day in the HRIS overtime export."""
    def edit(wb):
        ws = wb.active
        [row] = [r for r in range(2, ws.max_row + 1) if ws.cell(r, 3).value == emp_id]
        [col] = [c for c in range(8, ws.max_column + 1) if ws.cell(1, c).value == day]
        ws.cell(row, col, hours)
    edit_workbook(workdir / "hris_overtime.xlsx", edit)


def add_hris_row(workdir, emp_id, name, day="01-Dec-2026", hours=4):
    """Add an employee to the HRIS overtime export, with overtime on one day."""
    def edit(wb):
        ws = wb.active
        row = ws.max_row + 1
        ws.cell(row, 2, name)
        ws.cell(row, 3, emp_id)
        for col in range(8, ws.max_column + 1):
            ws.cell(row, col, hours if ws.cell(1, col).value == day else 0)
    edit_workbook(workdir / "hris_overtime.xlsx", edit)


def without_ignore_list():
    return dict(MSC_ATTENDANCE, ignore_list="")


# --- the whole output --------------------------------------------------------------------


def test_msc(workdir, check_expected):
    sheets = check(workdir, header=True)
    # Saved as "file / sheet"
    [name] = read_outputs(workdir, "* Department Check .xlsx")
    check_expected("department_check_msc", {f"{name} / {title}": rows for title, rows in sheets.items()})


# --- each case ---------------------------------------------------------------------------


def test_hris_overtime_on_a_day_missing_from_the_overtime_report(workdir):
    sheets = check(workdir)
    assert sheets[SHEET_OVERTIME] == [
        ["2026-12-05", KARYAWAN_12, "KARYAWAN 12", 6],
        ["2026-12-09", KARYAWAN_17, "KARYAWAN 17", 6],
    ]


def test_employee_missing_from_the_overtime_report(workdir):
    add_hris_row(workdir, KARYAWAN_01, "KARYAWAN 01")
    sheets = check(workdir, attendance=without_ignore_list())
    assert ["2026-12-01", KARYAWAN_01, "KARYAWAN 01", 4] in sheets[SHEET_OVERTIME]


def test_employee_missing_from_hris_isnt_listed(workdir):
    """HRIS lists only employees whose overtime was uploaded, so a missing employee is normal."""
    sheets = check(workdir, attendance=without_ignore_list())
    assert KARYAWAN_16 not in ids(sheets[SHEET_OVERTIME], 1)
    assert KARYAWAN_01 not in ids(sheets[SHEET_OVERTIME], 1)


def test_ignored_id_is_left_out(workdir):
    add_hris_row(workdir, KARYAWAN_01, "KARYAWAN 01")
    sheets = check(workdir)
    assert KARYAWAN_01 not in ids(sheets[SHEET_OVERTIME], 1)


def test_empty_sheet_says_nothing_to_report(workdir):
    # The sample's two HRIS-only days, set to 0
    set_hris_hours(workdir, KARYAWAN_12, "05-Dec-2026", 0)
    set_hris_hours(workdir, KARYAWAN_17, "09-Dec-2026", 0)
    sheets = check(workdir)
    assert sheets[SHEET_OVERTIME] == [[NOTHING, None, None, None]]


# --- which reports are given ---------------------------------------------------------------


def test_entry_in_either_report_counts(workdir):
    """KARYAWAN 12's HRIS-only day on 05/12 is in the OPTDRV Overtime report instead."""
    def edit(wb):
        ws = wb["REKAP OPR"]
        row = 10  # the first leftover row (ID 0) below the operators
        ws.cell(row, 2, "KARYAWAN 12")
        ws.cell(row, 3, KARYAWAN_12)
        ws.cell(row, 5, "PTM")
        for col in range(6, 37):
            ws.cell(row, col, 6 if col == 15 else None)  # column O is 5 Dec
    edit_workbook(workdir / "overtime_optdrv.xlsx", edit)

    sheets = check(workdir, optdrv=True)
    assert sheets[SHEET_OVERTIME] == [["2026-12-09", KARYAWAN_17, "KARYAWAN 17", 6]]


def test_report_left_out_counts_as_empty(workdir):
    """Only the OPTDRV Overtime report: every HRIS overtime day of an MSC employee is listed."""
    sheets = check(workdir, overtime=False, optdrv=True)
    rows = sheets[SHEET_OVERTIME]
    assert ["2026-12-05", KARYAWAN_12, "KARYAWAN 12", 6] in rows
    assert len(rows) > 2
    # Only department employees: the other departments' employees in HRIS are left out
    listed = set(ids(rows, 1))
    assert {"OBI-95010125", "OBI-95020325", "TMPWNI-9000002"}.isdisjoint(listed)


def test_result_line_in_the_log(workdir, caplog):
    with caplog.at_level(logging.INFO):
        check(workdir)
    assert "Overtime not in reports: 2 day(s)." in caplog.messages
    assert not [m for m in caplog.messages if "Not in HRIS" in m]
