"""Warnings for manual report dates outside the period or out of order.

These only warn (in the log); the run still finishes. Each test edits a copy
of a sample workbook in its temporary folder.
"""

import logging
from datetime import datetime

import pytest

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, OPTDRV_OVERTIME, PROD_ATTENDANCE, START, edit_workbook
from model.attendance.attendance_comparator import AttendanceComparator
from model.attendance.attendance_extractor import AttendanceExtractor
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime.overtime_extractor import OvertimeExtractor
from model.overtime_optdrv.overtime_optdrv_extractor import OvertimeOptdrvExtractor


@pytest.fixture
def warnings(caplog):
    caplog.set_level(logging.WARNING, logger="model.base_processor")

    def get():
        return [r.getMessage() for r in caplog.records if r.name == "model.base_processor"]
    return get


def set_cells(sheet_name, values):
    def edit(wb):
        for ref, value in values.items():
            wb[sheet_name][ref] = value
    return edit


def outputs(workdir, pattern):
    return sorted(workdir.glob(pattern))


# --- Overtime report: rows outside the payroll period ------------------------------

def outside(messages):
    return [m for m in messages if "outside the payroll period" in m]


def test_sample_overtime_row_after_the_period_is_reported(workdir, warnings):
    # PTM row 30 (KARYAWAN 13) is dated 2026-12-26, one day after the payroll period
    OvertimeExtractor().extract(MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"))
    assert outside(warnings()) == [
        'Overtime report (sheet "PTM"), row 30, OBI-91130625 KARYAWAN 13: date 2026-12-26 '
        "is outside the payroll period 2026-11-26 to 2026-12-25, so it was skipped"
    ]


def test_overtime_row_with_wrong_year_is_reported_and_run_finishes(workdir, warnings):
    edit_workbook(workdir / "overtime_msc.xlsx", set_cells("PTM", {"F21": datetime(2025, 12, 3)}))
    OvertimeComparator().compare(
        MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"), str(workdir / "hris_overtime.xlsx")
    )
    assert (
        'Overtime report (sheet "PTM"), row 21, OBI-90080825 KARYAWAN 08: date 2025-12-03 '
        "is outside the payroll period 2026-11-26 to 2026-12-25, so it was skipped"
    ) in warnings()
    assert len(outputs(workdir, "* Overtime Comparison .xlsx")) == 2  # PTM and TMP; no PM data


# --- Attendance and OPTDRV Overtime reports: the date row -------------------------

@pytest.mark.parametrize(
    "settings, file_name",
    [(MSC_ATTENDANCE, "attendance_msc.xlsx"), (PROD_ATTENDANCE, "attendance_prod.xlsx")],
)
def test_sample_attendance_date_rows_give_no_warnings(workdir, warnings, settings, file_name):
    # The labels after the dates (H, OFF, CT, D) are not checked
    AttendanceExtractor().extract(settings, START, END, str(workdir / file_name))
    assert warnings() == []


def test_sample_optdrv_date_rows_give_no_warnings(workdir, warnings):
    OvertimeOptdrvExtractor().extract(OPTDRV_OVERTIME, START, END, str(workdir / "overtime_optdrv.xlsx"))
    assert warnings() == []


def test_one_wrong_year_in_the_date_row_is_reported_once(workdir, warnings):
    edit_workbook(workdir / "attendance_msc.xlsx", set_cells("MSC", {"G4": datetime(2025, 11, 27)}))
    AttendanceExtractor().extract(MSC_ATTENDANCE, START, END, str(workdir / "attendance_msc.xlsx"))
    assert warnings() == [
        'Manual report (sheet "MSC"), date row 4, cell G4: 2025-11-27 is not the next day (expected 2026-11-27)'
    ]
    assert len(outputs(workdir, "* MSC * Attendance .xlsx")) == 2  # PTM and TMP; no PM data


def test_empty_cell_in_the_date_row_is_reported_once(workdir, warnings):
    edit_workbook(workdir / "attendance_msc.xlsx", set_cells("MSC", {"H4": None}))
    AttendanceComparator().compare(
        MSC_ATTENDANCE, START, END, str(workdir / "attendance_msc.xlsx"), str(workdir / "hris_attendance.xlsx")
    )
    assert warnings() == ['Manual report (sheet "MSC"), date row 4, cell H4: (empty) is not a date']


def test_skipped_day_in_the_date_row_is_reported_once(workdir, warnings):
    def drop_dec_10(wb):
        ws = wb["MSC"]
        col = next(c.column for c in ws[4] if c.value == datetime(2026, 12, 10))
        ws.delete_cols(col)
    edit_workbook(workdir / "attendance_msc.xlsx", drop_dec_10)
    AttendanceExtractor().extract(MSC_ATTENDANCE, START, END, str(workdir / "attendance_msc.xlsx"))
    [message] = warnings()
    assert message.endswith("2026-12-11 is not the next day (expected 2026-12-10)")


def test_text_that_is_not_a_date_in_the_optdrv_date_row_is_reported(workdir, warnings):
    edit_workbook(workdir / "overtime_optdrv.xlsx", set_cells("REKAP DRV", {"G3": "2026-11-31"}))
    OvertimeOptdrvExtractor().extract(OPTDRV_OVERTIME, START, END, str(workdir / "overtime_optdrv.xlsx"))
    assert warnings() == ['Manual report (sheet "REKAP DRV"), date row 3, cell G3: "2026-11-31" is not a date']
