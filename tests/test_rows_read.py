"""The log line saying which rows of each report and HRIS export sheet were read, with the row and
employee counts."""

import logging

import pytest

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, OPTDRV_OVERTIME, START
from model.attendance.attendance_comparator import AttendanceComparator
from model.attendance.attendance_extractor import AttendanceExtractor
from model.base_processor import BaseProcessor
from model.department_check.department_checker import DepartmentChecker
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime.overtime_extractor import OvertimeExtractor
from model.overtime_optdrv.overtime_optdrv_comparator import OvertimeOptdrvComparator
from model.overtime_optdrv.overtime_optdrv_extractor import OvertimeOptdrvExtractor

ATTENDANCE = ['Sheet "MSC": data rows 5 to 22 (18 rows, last row from column A), 17 employees, 1 ignored, '
              "columns 6 to 35"]
# Overtime counts employee blocks: an employee repeated in a sheet counts twice
OVERTIME = ['Sheet "TMP": data rows 9 to 23 (15 rows, last row from column K), 6 employee blocks',
            'Sheet "PTM": data rows 9 to 35 (27 rows, last row from column K), 11 employee blocks']
OPTDRV = [f'Sheet "{name}": data rows 4 to 12 (9 rows, last row from column A), 9 employees, columns 6 to 35'
          for name in ("REKAP DRV", "REKAP OPR")]
# The HRIS export has no row counter column: it is read to the sheet's last row
HRIS_ATTENDANCE = ['Sheet "Kehadiran": data rows 2 to 23 (22 rows), 22 employees, columns 5 to 34']
HRIS_OVERTIME = ['Sheet "Rekap Lembur": data rows 2 to 20 (19 rows), 19 employees, columns 8 to 37']
HRIS_OPTDRV = ['Sheet "Rekap Lembur": data rows 2 to 14 (13 rows), 13 employees, columns 8 to 37']

RUNS = {
    "attendance extract": (lambda w: AttendanceExtractor().extract(
        MSC_ATTENDANCE, START, END, str(w / "attendance_msc.xlsx")), ATTENDANCE),
    "attendance compare": (lambda w: AttendanceComparator().compare(
        MSC_ATTENDANCE, START, END, str(w / "attendance_msc.xlsx"), str(w / "hris_attendance.xlsx")),
        ATTENDANCE + HRIS_ATTENDANCE),
    "overtime extract": (lambda w: OvertimeExtractor().extract(
        MSC_OVERTIME, START, END, str(w / "overtime_msc.xlsx")), OVERTIME),
    "overtime compare": (lambda w: OvertimeComparator().compare(
        MSC_OVERTIME, START, END, str(w / "overtime_msc.xlsx"), str(w / "hris_overtime.xlsx")),
        OVERTIME + HRIS_OVERTIME),
    "optdrv extract": (lambda w: OvertimeOptdrvExtractor().extract(
        OPTDRV_OVERTIME, START, END, str(w / "overtime_optdrv.xlsx")), OPTDRV),
    "optdrv compare": (lambda w: OvertimeOptdrvComparator().compare(
        OPTDRV_OVERTIME, START, END, str(w / "overtime_optdrv.xlsx"), str(w / "hris_overtime_optdrv.xlsx")),
        OPTDRV + HRIS_OPTDRV),
    "department check": (lambda w: DepartmentChecker().check(
        MSC_ATTENDANCE, MSC_OVERTIME, None, START, END, str(w / "attendance_msc.xlsx"), str(w / "overtime_msc.xlsx"),
        None, str(w / "hris_overtime.xlsx")), ATTENDANCE + OVERTIME + HRIS_OVERTIME),
}


def rows_read(caplog):
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith('Sheet "')]


@pytest.mark.parametrize("run", RUNS)
def test_each_report_logs_the_rows_it_read(run, workdir, caplog):
    job, expected = RUNS[run]
    with caplog.at_level(logging.INFO):
        job(workdir)
    assert rows_read(caplog) == expected


def test_one_row_and_one_employee(caplog):
    class Sheet:
        title = "TMP"
    with caplog.at_level(logging.INFO):
        BaseProcessor().log_rows_read(Sheet(), 9, 9, 11, 1)
    assert rows_read(caplog) == ['Sheet "TMP": data rows 9 to 9 (1 row, last row from column K), 1 employee']


def test_no_row_counter_and_other_units(caplog):
    class Sheet:
        title = "TMP"
    with caplog.at_level(logging.INFO):
        BaseProcessor().log_rows_read(Sheet(), 9, 9, None, 1, unit="employee block")
        BaseProcessor().log_rows_read(Sheet(), 9, 10, None, 2, unit="employee block")
    assert rows_read(caplog) == ['Sheet "TMP": data rows 9 to 9 (1 row), 1 employee block',
                                 'Sheet "TMP": data rows 9 to 10 (2 rows), 2 employee blocks']
