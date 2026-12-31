"""Overtime Compare: each employee's total against the HRIS export's last column (warn only)."""

import logging

import pytest

from conftest import END, MSC_OVERTIME, START, edit_workbook, read_outputs
from model.helper.log_parts import of
from model.overtime.overtime_comparator import OvertimeComparator

FIRST_DATE_COL = 8  # H, 26 November
TOTAL_COL = 38  # AL, after 30 days
KARYAWAN_03, KARYAWAN_08 = "OBI-90030626", "OBI-90080825"

SAMPLE = [
    'Overtime report (sheet "TMP"), row 12, OBI-90050325 KARYAWAN 05: total in column L is 12, but the HRIS total is 10',
    'Overtime report (sheet "TMP"), row 20, OBI-91150326 KARYAWAN 15: total in column L is 8, but the HRIS total is 10',
    'Overtime report (sheet "PTM"), row 15, OBI-9060423 KARYAWAN 06: total in column L is 16, but the HRIS total is 18',
    'Overtime report (sheet "PTM"), row 21, OBI-90080825 KARYAWAN 08: total in column L is 8, but the HRIS total is 0',
    'Overtime report (sheet "PTM"), row 25, OBI-9100223 KARYAWAN 10: total in column L is 4, but the HRIS total is 6',
    'Overtime report (sheet "PTM"), row 27, OBI-91120325 KARYAWAN 12: total in column L is 0, but the HRIS total is 6',
    # One of its rows is dated 26 December, outside the payroll period
    'Overtime report (sheet "PTM"), row 29, OBI-91130625 KARYAWAN 13: total in column L is 8, but the HRIS total is 4',
    'Overtime report (sheet "PTM"), row 32, OBI-91160125 KARYAWAN 16: '
    "total in column L is 8, but the employee isn't in the HRIS export",
    'Overtime report (sheet "PTM"), row 34, OBI-91170625 KARYAWAN 17: total in column L is 4, but the HRIS total is 10',
]


@pytest.fixture
def compare(workdir, caplog):
    """Run the compare; returns its lines about the totals."""
    caplog.set_level(logging.INFO)

    def run(start=START, end=END):
        caplog.clear()
        OvertimeComparator().compare(MSC_OVERTIME, start, end, str(workdir / "overtime_msc.xlsx"),
                                     str(workdir / "hris_overtime.xlsx"))
        return [m for m in caplog.messages if any(t in m for t in (
            "HRIS total", "with HRIS", "column L is", "column K adds up", "HRIS export has"))]
    return run


def edit_report(workdir, sheet="PTM", **cells):
    def edit(wb):
        for cell, value in cells.items():
            wb[sheet][cell] = value
    edit_workbook(workdir / "overtime_msc.xlsx", edit)


def edit_hris(workdir, edit):
    edit_workbook(workdir / "hris_overtime.xlsx", lambda wb: edit(wb.active))


def keep_first_days(ws, days):
    """Make the export cover only its first days, with the total added up again."""
    ws.delete_cols(FIRST_DATE_COL + days, 30 - days)
    total = FIRST_DATE_COL + days
    for row in range(2, ws.max_row + 1):
        ws.cell(row, total).value = sum(ws.cell(row, c).value or 0 for c in range(FIRST_DATE_COL, total))


def about(lines, employee_id):
    return [line.split(": ", 1)[1] for line in lines if employee_id in line]


@pytest.mark.parametrize("period", [(START, END), ("2026-12-15", "2026-12-15")])
def test_sample_differences_whatever_dates_are_selected(compare, period):
    assert compare(*period) == SAMPLE


def test_outputs_are_unchanged(workdir, compare, check_expected):
    compare()
    check_expected("overtime_compare_msc", read_outputs(workdir, "* MSC * Overtime Comparison .xlsx"))


def test_each_run_starts_afresh(workdir, caplog):
    """The app keeps one comparator per page: a second click must not add the first run's totals."""
    comparator = OvertimeComparator()
    for _ in range(2):
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            comparator.compare(MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"),
                               str(workdir / "hris_overtime.xlsx"))
        assert [m for m in caplog.messages if m in SAMPLE] == SAMPLE
        assert "blocks added" not in caplog.text


def test_an_employees_blocks_are_added(workdir, compare):
    edit_report(workdir, C11=KARYAWAN_03, D11="KARYAWAN 03", L11=6)  # row 9's block has 4
    assert about(compare(), KARYAWAN_03) == ["total in column L is 10 (2 blocks added), but the HRIS total is 4"]


def test_blocks_in_two_sheets_are_added(workdir, compare):
    edit_report(workdir, "TMP", C16=KARYAWAN_03, D16="KARYAWAN 03", L16=6)
    assert about(compare(), KARYAWAN_03) == ["total in column L is 10 (2 blocks added), but the HRIS total is 4"]


def test_an_employee_with_no_overtime_and_not_in_hris_isnt_warned(workdir, compare):
    edit_report(workdir, L32=0)  # KARYAWAN 16
    assert about(compare(), "OBI-91160125") == []


@pytest.mark.parametrize("value, what", [
    (None, "total in column L is empty"),
    ("abc", 'the total "abc" in column L can\'t be read'),
])
def test_a_total_that_cant_be_compared(workdir, compare, value, what):
    edit_report(workdir, L21=value)
    assert about(compare(), KARYAWAN_08) == [f"{what}, so it wasn't compared with the HRIS total"]


def test_a_sheet_with_no_totals_is_warned_once(workdir, compare):
    edit_report(workdir, "TMP", **{f"L{row}": None for row in (9, 12, 16, 18, 20, 22)})
    lines = compare()
    assert [m for m in lines if '"TMP"' in m] == [
        'Overtime report (sheet "TMP"): column L has no totals, so they weren\'t compared with HRIS']
    assert [m for m in lines if '"PTM"' in m] == [m for m in SAMPLE if '"PTM"' in m]


def test_an_unreadable_hris_total(workdir, compare):
    edit_hris(workdir, lambda ws: ws.cell(2, TOTAL_COL, "abc"))
    assert about(compare(), KARYAWAN_03) == ['the HRIS total "abc" can\'t be read']


# --- exports that cover part of the payroll period --------------------------------------------


def test_part_of_the_period_uses_the_days_in_the_export(workdir, compare):
    edit_hris(workdir, lambda ws: keep_first_days(ws, 5))  # 26 to 30 November
    lines = compare("2026-11-26", "2026-11-30")
    # Only KARYAWAN 16 (28 November, not in HRIS): the other differences are in December
    assert [line.split("), ")[1] for line in lines] == [
        "row 32, OBI-91160125 KARYAWAN 16: column K adds up to 8 from 2026-11-26 to 2026-11-30, "
        "but the employee isn't in the HRIS export"]


def test_part_of_the_period_with_a_difference(workdir, compare):
    edit_hris(workdir, lambda ws: keep_first_days(ws, 6))  # to 1 December: KARYAWAN 06 has 6, HRIS 8
    assert about(compare("2026-11-26", "2026-12-01"), "OBI-9060423") == [
        "column K adds up to 16 from 2026-11-26 to 2026-12-01, but the HRIS total is 18"]


@pytest.mark.parametrize("days, at", [(30, TOTAL_COL), (5, 13)])
def test_the_exports_extra_empty_day_isnt_counted(workdir, compare, days, at):
    """An extra date column with nothing in it, before the total. For 5 days it is 1 December,
    when the report has overtime."""
    before = {30: SAMPLE, 5: None}[days]

    def edit(ws):
        if days < 30:
            keep_first_days(ws, days)
    edit_hris(workdir, edit)
    period = (START, END) if days == 30 else ("2026-11-26", "2026-11-30")
    before = before or compare(*period)

    def add_column(ws):
        ws.insert_cols(at)
        ws.cell(1, at, "26-Dec-2026" if days == 30 else "01-Dec-2026")
    edit_hris(workdir, add_column)
    assert compare(*period) == before


# --- exports that can't be checked -------------------------------------------------------------


def test_an_export_without_a_total_column(workdir, compare, caplog):
    edit_hris(workdir, lambda ws: ws.delete_cols(TOTAL_COL))
    assert compare() == ["The HRIS totals weren't checked: the export's last column is a date, not a total."]


def test_an_export_with_overtime_outside_the_period(workdir, compare):
    def edit(ws):
        ws.insert_cols(TOTAL_COL)
        ws.cell(1, TOTAL_COL, "26-Dec-2026")
        ws.cell(2, TOTAL_COL, 4)
    edit_hris(workdir, edit)
    assert compare() == ["The HRIS totals weren't checked: the export has overtime outside the payroll period "
                         "2026-11-26 to 2026-12-25."]


def test_the_log_panels_parts(compare, caplog):
    compare()
    parts = [of(r) for r in caplog.records if of(r)]
    headings = [p for p in parts if p.get("report") == "Totals against HRIS"]
    assert [p["sheet"] for p in headings] == ["TMP", "PTM"]
    assert parts[parts.index(headings[0]) + 1] == {
        "kind": "row", "sheet": "TMP", "rows": "Row 12", "id": "OBI-90050325", "name": "KARYAWAN 05", "date": "",
        "text": "total in column L is 12, but the HRIS total is 10"}
