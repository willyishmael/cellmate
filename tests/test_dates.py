"""HRIS dates without a year ("26/11") take their year from the selected period."""

from datetime import datetime, timedelta

import pytest

from conftest import END, MSC_ATTENDANCE, START, edit_workbook, read_outputs
from model.attendance.attendance_comparator import AttendanceComparator
from model.helper.date_utils import format_date


@pytest.mark.parametrize("value, period_start, expected", [
    ("26/11", "2026-11-26", "2026-11-26"),
    ("05/12", "2026-11-26", "2026-12-05"),
    ("26/12", "2026-12-26", "2026-12-26"),
    ("05/01", "2026-12-26", "2027-01-05"),  # a month before the start month: next year
    ("25/01", "2026-12-26", "2027-01-25"),
    ("25/02", "2027-01-26", "2027-02-25"),
    ("26-Dec-2026", "2027-01-26", "2026-12-26"),  # already has a year: unchanged
    ("31/12/2026", "2027-01-26", "2026-12-31"),
])
def test_year_comes_from_the_period(value, period_start, expected):
    assert format_date(value, period_start) == expected


def test_year_does_not_depend_on_today(set_today):
    set_today(datetime(2027, 6, 1))
    assert format_date("26/11", "2026-11-26") == "2026-11-26"


SHIFT = timedelta(days=30)  # 26 Nov - 25 Dec becomes 26 Dec - 25 Jan


def shift(day: str) -> str:
    return (datetime.strptime(day, "%Y-%m-%d") + SHIFT).strftime("%Y-%m-%d")


def test_december_january_period_run_in_january(workdir, set_today):
    """Same sample, moved 30 days later and run in January: same results, 30 days later."""
    AttendanceComparator().compare(
        MSC_ATTENDANCE, START, END, str(workdir / "attendance_msc.xlsx"), str(workdir / "hris_attendance.xlsx")
    )
    normal = read_outputs(workdir, f"{START} to {END} *.xlsx")

    def move_manual_dates(wb):
        ws = wb["MSC"]
        for cell in ws[4]:
            if isinstance(cell.value, datetime):
                cell.value = cell.value + SHIFT

    def move_hris_dates(wb):
        ws = wb.active
        for cell in ws[1]:
            if isinstance(cell.value, str) and len(cell.value) == 5 and cell.value[2] == "/":
                day = datetime.strptime(f"{cell.value}/2026", "%d/%m/%Y") + SHIFT
                cell.value = day.strftime("%d/%m")  # still no year, as HRIS writes it

    edit_workbook(workdir / "attendance_msc.xlsx", move_manual_dates)
    edit_workbook(workdir / "hris_attendance.xlsx", move_hris_dates)

    set_today(datetime(2027, 1, 10))
    AttendanceComparator().compare(
        MSC_ATTENDANCE, shift(START), shift(END),
        str(workdir / "attendance_msc.xlsx"), str(workdir / "hris_attendance.xlsx"),
    )
    moved = read_outputs(workdir, f"{shift(START)} to {shift(END)} *.xlsx")

    assert len(moved) == len(normal) == 2  # PTM and TMP; the sample has no PM data
    for code in ("PTM", "TMP"):
        [before] = [rows for name, rows in normal.items() if f" {code} " in name]
        [after] = [rows for name, rows in moved.items() if f" {code} " in name]
        expected = [before[0]] + [r[:3] + [shift(r[3])] + r[4:] for r in before[1:]]
        assert after == expected, f"{code} differs"
