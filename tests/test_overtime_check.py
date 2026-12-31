"""The overtime report check: each row's date, hours and total (warn only)."""

import logging
from datetime import date, datetime, time

import pytest

from conftest import END, MSC_OVERTIME, START, edit_workbook
from model.helper.overtime_row_check import parse_clock, parse_hours, payroll_period
from model.overtime.overtime_extractor import OvertimeExtractor

SAMPLE_WARNINGS = [
    # The sample template ticks PM, and the report has no PM sheet
    "Overtime report: PM is ticked, but none of the sheets read (TMP, PTM) is a PM sheet. "
    "The company comes from the sheet name.",
    'Overtime report (sheet "PTM"), row 23, OBI-90090626 KARYAWAN 09, 2026-12-02: '
    "18:00 to 22:00 is 4 hours, but column J says 3(X2)",
    'Overtime report (sheet "PTM"), row 25, OBI-9100223 KARYAWAN 10, 2026-12-04: '
    "total in column K is 4, but 3(X2) makes 6",
    'Overtime report (sheet "PTM"), row 27, OBI-91120325 KARYAWAN 12, 2026-12-05: finish (I) is empty',
    'Overtime report (sheet "PTM"), row 27, OBI-91120325 KARYAWAN 12, 2026-12-05: '
    "total in column K is 0, but 3 makes 3",
    'Overtime report (sheet "PTM"), row 30, OBI-91130625 KARYAWAN 13: '
    "date 2026-12-26 is outside the payroll period 2026-11-26 to 2026-12-25, so it was skipped",
]
ROW_21 = 'Overtime report (sheet "PTM"), row 21, OBI-90080825 KARYAWAN 08'  # 3 Dec, SIANG 18:00-22:00, 4(X2), 8


@pytest.fixture
def warnings(caplog):
    caplog.set_level(logging.WARNING, logger="model.base_processor")
    return lambda: [r.getMessage() for r in caplog.records if r.name == "model.base_processor"]


def extract(workdir, start=START, end=END):
    OvertimeExtractor().extract(MSC_OVERTIME, start, end, str(workdir / "overtime_msc.xlsx"))


def set_row_21(workdir, **cells):
    """Change KARYAWAN 08's row (PTM row 21): date F, shift G, start H, finish I, hours J, total K."""
    columns = {"date": "F", "shift": "G", "start": "H", "finish": "I", "hours": "J", "total": "K"}
    def edit(wb):
        for key, value in cells.items():
            wb["PTM"][f"{columns[key]}21"] = value
    edit_workbook(workdir / "overtime_msc.xlsx", edit)


# --- the sample report --------------------------------------------------------------------


def test_sample_report_warnings(workdir, warnings):
    extract(workdir)
    assert warnings() == SAMPLE_WARNINGS


def test_one_day_run_checks_the_whole_report(workdir, warnings):
    """Only 3 Dec is extracted, but every row is checked, and the period's other days aren't flagged."""
    extract(workdir, "2026-12-03", "2026-12-03")
    assert warnings() == SAMPLE_WARNINGS


# --- planted rows ---------------------------------------------------------------------------


@pytest.mark.parametrize("cells", [
    {"start": time(22, 0), "finish": time(2, 0), "hours": "4(X2)", "total": 8},   # past midnight
    {"start": time(18, 0), "finish": time(21, 30), "hours": "3,5(X2)", "total": 7},  # minutes
    {"start": "18:00", "finish": "22:00", "hours": "4 (x2)", "total": 8},         # times typed as text
    {"hours": "4(X1)", "total": 4, "finish": time(22, 0)},
    {"hours": 4, "total": 4},                                                     # a number, no multiplier
])
def test_rows_that_add_up_give_no_warning(workdir, warnings, cells):
    set_row_21(workdir, **cells)
    extract(workdir)
    assert not [w for w in warnings() if w.startswith(ROW_21)]


@pytest.mark.parametrize("cells, message", [
    ({"start": time(22, 0), "finish": time(1, 0), "hours": "4(X2)"},
     ", 2026-12-03: 22:00 to 01:00 is 3 hours, but column J says 4(X2)"),
    ({"hours": "4(X2)", "total": 4}, ", 2026-12-03: total in column K is 4, but 4(X2) makes 8"),
    ({"hours": "4 jam"}, ', 2026-12-03: "4 jam" in column J can\'t be read as hours'),
    ({"finish": "jam 10"}, ', 2026-12-03: the time "jam 10" in column I can\'t be read'),
    ({"total": "delapan"}, ', 2026-12-03: the total "delapan" in column K can\'t be read'),
    ({"date": None}, ": date (F) is empty, so the row was skipped"),
    ({"date": "tgl 3"}, ': the date "tgl 3" in column F can\'t be read'),
    ({"date": datetime(2026, 11, 25)},
     ": date 2026-11-25 is outside the payroll period 2026-11-26 to 2026-12-25, so it was skipped"),
])
def test_rows_that_dont_add_up_are_reported(workdir, warnings, cells, message):
    set_row_21(workdir, **cells)
    extract(workdir)
    assert ROW_21 + message in warnings()


# --- rows not filled completely ---------------------------------------------------------------


@pytest.mark.parametrize("cells, message", [
    ({"start": None}, ", 2026-12-03: start (H) is empty"),
    ({"total": None}, ", 2026-12-03: total (K) is empty, so the row was skipped"),
    ({"start": None, "total": None}, ", 2026-12-03: start (H) and total (K) are empty, so the row was skipped"),
    ({"date": None, "start": None, "finish": None},
     ": date (F), start (H) and finish (I) are empty, so the row was skipped"),
])
def test_rows_not_filled_completely(workdir, warnings, cells, message):
    set_row_21(workdir, **cells)
    extract(workdir)
    assert [w for w in warnings() if w.startswith(ROW_21) and "empty" in w] == [ROW_21 + message]


def test_a_row_with_only_a_start_is_flagged(workdir, warnings):
    def edit(wb):
        wb["PTM"]["H24"] = time(18, 0)  # an empty row between blocks gets a start time
    edit_workbook(workdir / "overtime_msc.xlsx", edit)
    extract(workdir)
    assert [w for w in warnings() if ", row 24," in w] == [
        'Overtime report (sheet "PTM"), row 24, OBI-90090626 KARYAWAN 09: '
        "date (F), shift (G), finish (I) and hours (J) are empty, so the row was skipped"]  # K has a 0


def test_empty_rows_and_a_zero_total_alone_arent_flagged(workdir, warnings):
    """The sample's TMP row 23 has only a total of 0 (the formula of an empty last row)."""
    extract(workdir)
    assert not [w for w in warnings() if '(sheet "TMP"), row 23' in w]


EMPTY_ROW = {"date": None, "shift": None, "start": None, "finish": time(0, 0), "hours": "0(X2)", "total": 0}


@pytest.mark.parametrize("cells", [
    {},                                                    # as prefilled in the report
    {"finish": time(18, 0)},                               # a typed finish
    {"finish": None, "hours": "0(X1)"},
    {"hours": 0, "total": None},
    {"finish": None, "hours": None, "total": None},
])
def test_unused_rows_arent_flagged(workdir, warnings, cells):
    set_row_21(workdir, **{**EMPTY_ROW, **cells})
    extract(workdir)
    assert not [w for w in warnings() if w.startswith(ROW_21)]


@pytest.mark.parametrize("cells, message", [
    # Nothing filled in but the hours or the total
    ({"hours": "5(X2)", "total": 10}, ": date (F), shift (G) and start (H) are empty, so the row was skipped"),
    ({"hours": None, "total": 10},
     ": date (F), shift (G), start (H) and hours (J) are empty, so the row was skipped"),
    # Only a date
    ({"date": datetime(2026, 12, 3)},
     ", 2026-12-03: shift (G) and start (H) are empty and hours (J) is 0, so the row was skipped"),
    ({"date": datetime(2026, 12, 3), "finish": None, "hours": None, "total": None},
     ", 2026-12-03: shift (G), start (H), finish (I), hours (J) and total (K) are empty, so the row was skipped"),
    # Filled in, but the hours were forgotten
    ({"date": datetime(2026, 12, 3), "shift": "SIANG", "start": time(18, 0), "finish": time(18, 0)},
     ", 2026-12-03: hours (J) is 0, so the row was skipped"),
])
def test_rows_started_on_a_prefilled_row(workdir, warnings, cells, message):
    set_row_21(workdir, **{**EMPTY_ROW, **cells})
    extract(workdir)
    assert [w for w in warnings() if w.startswith(ROW_21)] == [ROW_21 + message]


def test_zero_hours_with_a_typed_total_isnt_called_skipped(workdir, warnings):
    set_row_21(workdir, hours="0(X2)")  # the total stays 8, so Extract still reads the row
    extract(workdir)
    assert f"{ROW_21}, 2026-12-03: hours (J) is 0" in warnings()


@pytest.mark.parametrize("cells, message", [
    ({"finish": None}, ", 2026-12-03: finish (I) is empty"),
    ({"total": None}, ", 2026-12-03: total (K) is empty, so the row was skipped"),
])
def test_an_empty_formula_column_is_flagged(workdir, warnings, cells, message):
    set_row_21(workdir, **cells)
    extract(workdir)
    assert [w for w in warnings() if w.startswith(ROW_21)] == [ROW_21 + message]


# --- overtime inside the shift, and shift names ------------------------------------------------


@pytest.mark.parametrize("cells, inside", [
    ({"start": time(16, 0), "hours": "6(X2)", "total": 12}, "overtime 16:00 to 22:00 overlaps the SIANG shift"),
    ({"shift": "MALAM", "start": time(5, 0), "finish": time(8, 0), "hours": "3(X2)", "total": 6},
     "overtime 05:00 to 08:00 overlaps the MALAM shift"),
    ({"shift": "MALAM", "start": time(17, 0), "finish": time(20, 0), "hours": "3(X2)", "total": 6},
     "overtime 17:00 to 20:00 overlaps the MALAM shift"),
    ({"shift": "PAGI", "start": time(17, 0), "finish": time(8, 0), "hours": "15(X2)", "total": 30},
     "overtime 17:00 to 08:00 overlaps the PAGI shift"),
    # Past the break
    ({"start": time(11, 0), "finish": time(14, 0), "hours": "3(X2)", "total": 6},
     "overtime 11:00 to 14:00 overlaps the SIANG shift"),
    ({"shift": "PAGI", "start": time(12, 0), "finish": time(14, 0), "hours": "2(X2)", "total": 4},
     "overtime 12:00 to 14:00 overlaps the PAGI shift"),
    ({"shift": "MALAM", "start": time(23, 0), "finish": time(2, 0), "hours": "3(X2)", "total": 6},
     "overtime 23:00 to 02:00 overlaps the MALAM shift"),
    ({"shift": "MALAM", "start": time(0, 30), "finish": time(3, 0), "hours": "2,5(X2)", "total": 5},
     "overtime 00:30 to 03:00 overlaps the MALAM shift"),
])
def test_overtime_inside_the_shift(workdir, warnings, cells, inside):
    set_row_21(workdir, **cells)
    extract(workdir)
    assert [w for w in warnings() if w.startswith(ROW_21)] == [f"{ROW_21}, 2026-12-03: {inside}"]


@pytest.mark.parametrize("cells", [
    {},                                                                                  # SIANG from 18:00
    {"shift": "MALAM", "start": time(6, 0), "finish": time(9, 0), "hours": "3(X2)", "total": 6},   # MALAM until 06:00
    {"shift": "MALAM", "start": time(13, 0), "finish": time(19, 0), "hours": "6(X2)", "total": 12},  # until 19:00
    {"shift": "Siang ", "start": time(18, 0)},                                           # capitals and spaces
    # Inside the break
    {"start": time(12, 0), "finish": time(13, 0), "hours": "1(X2)", "total": 2},         # SIANG
    {"shift": "PAGI", "start": time(12, 0), "finish": time(13, 0), "hours": "1(X2)", "total": 2},
    {"shift": "MALAM", "start": time(0, 0), "finish": time(1, 0), "hours": "1(X2)", "total": 2},
    {"shift": "MALAM", "start": time(0, 15), "finish": time(0, 45), "hours": "0,5(X2)", "total": 1},
])
def test_overtime_outside_the_shift(workdir, warnings, cells):
    set_row_21(workdir, **cells)
    extract(workdir)
    assert not [w for w in warnings() if w.startswith(ROW_21)]


def test_unknown_shift_name(workdir, warnings):
    set_row_21(workdir, shift="SORE", start=time(7, 0), finish=time(11, 0))  # inside SIANG's hours, but not checked
    extract(workdir)
    assert [w for w in warnings() if w.startswith(ROW_21)] == [
        f'{ROW_21}, 2026-12-03: shift "SORE" isn\'t one Cellmate knows (SIANG, PAGI, MALAM), '
        "so its hours weren't checked and Time In and Time Out are empty"]


def test_warnings_dont_stop_the_run(workdir, warnings):
    set_row_21(workdir, hours="4 jam", date=None)
    extract(workdir)
    assert sorted(f.name for f in workdir.glob("* Overtime .xlsx"))  # still saved


# --- the parts ------------------------------------------------------------------------------


@pytest.mark.parametrize("text, parsed", [
    ("4(X2)", (4, 2)), ("4 (x2)", (4, 2)), ("4(X1)", (4, 1)), ("4", (4, 1)), (4, (4, 1)),
    ("3,5(X2)", (3.5, 2)), ("3.5 ( X 2 )", (3.5, 2)), ("2(X1,5)", (2, 1.5)),
    ("4 jam", None), ("X2", None), ("", None), (True, None),
])
def test_parse_hours(text, parsed):
    assert parse_hours(text) == parsed


@pytest.mark.parametrize("value, hours", [
    (time(18, 30), 18.5), (datetime(2026, 12, 3, 6, 0), 6), ("18:30", 18.5), ("18.30", 18.5),
    (0.75, 18), ("25:00", None), ("jam 10", None),
])
def test_parse_clock(value, hours):
    assert parse_clock(value) == hours


@pytest.mark.parametrize("start, end, period", [
    ("2026-12-10", "2026-12-10", (date(2026, 11, 26), date(2026, 12, 25))),
    ("2026-11-26", "2026-12-25", (date(2026, 11, 26), date(2026, 12, 25))),
    ("2026-12-26", "2026-12-26", (date(2026, 12, 26), date(2027, 1, 25))),
    ("2027-01-05", "2027-01-05", (date(2026, 12, 26), date(2027, 1, 25))),
    ("2026-12-20", "2026-12-27", (date(2026, 11, 26), date(2027, 1, 25))),  # spans two periods
])
def test_payroll_period(start, end, period):
    assert payroll_period(start, end) == period
