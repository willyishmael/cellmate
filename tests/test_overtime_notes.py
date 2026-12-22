"""The Keterangan of a day with more than one overtime row, and the
"Empty notes use the row above" option.

In the sample's PTM sheet, KARYAWAN 07 has two rows on 2026-11-30 (rows 18 and 19),
both noted "PERBAIKAN PANEL". Notes are in column M.
"""

from datetime import datetime, time

import pytest

from conftest import END, MSC_OVERTIME, START, edit_workbook, read_outputs, rows_as_dicts
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime.overtime_extractor import OvertimeExtractor

NOTES = 13  # column M


def extract(workdir, settings):
    OvertimeExtractor().extract(settings, START, END, str(workdir / "overtime_msc.xlsx"))
    return read_outputs(workdir, "* MSC * Overtime .xlsx")


def compare(workdir, settings):
    OvertimeComparator().compare(
        settings, START, END, str(workdir / "overtime_msc.xlsx"), str(workdir / "hris_overtime.xlsx"),
    )
    return read_outputs(workdir, "* MSC * Overtime Comparison .xlsx")


@pytest.fixture(params=[extract, compare], ids=["extract", "compare"])
def run(request):
    return request.param


def karyawan_07(outputs):
    """KARYAWAN 07's row on 2026-11-30: (overtime, Keterangan)."""
    rows = [r for f in outputs.values() for r in rows_as_dicts(f)
            if r["Nama Karyawan"] == "KARYAWAN 07" and r["Tanggal"] == "2026-11-30"]
    [row] = rows
    return row["Overtime"], row["Keterangan"]


def set_notes(workdir, **cells):
    def edit(wb):
        for row, note in cells.items():
            wb["PTM"].cell(int(row[1:]), NOTES).value = note
    edit_workbook(workdir / "overtime_msc.xlsx", edit)


def test_the_same_note_twice_appears_once(workdir, run):
    assert karyawan_07(run(workdir, MSC_OVERTIME)) == (8, "PERBAIKAN PANEL")


def test_different_notes_are_joined_in_report_order(workdir, run):
    set_notes(workdir, r19="GANTI KRAN")
    assert karyawan_07(run(workdir, MSC_OVERTIME)) == (8, "PERBAIKAN PANEL; GANTI KRAN")


def test_an_empty_note_is_left_out(workdir, run):
    # Row 18 starts the block, so its empty note isn't taken from the employee above
    set_notes(workdir, r18=None, r19="GANTI KRAN")
    assert karyawan_07(run(workdir, MSC_OVERTIME)) == (8, "GANTI KRAN")


def test_notes_are_joined_across_sheets(workdir, run):
    def edit(wb):
        ws = wb.create_sheet("PTM 2")
        for col, value in {3: "OBI-90070526", 4: "KARYAWAN 07", 6: datetime(2026, 11, 30), 7: "SIANG",
                           8: time(20, 0), 9: time(21, 0), 10: "1(X2)", 11: 2, NOTES: "LAS PIPA"}.items():
            ws.cell(9, col).value = value
    edit_workbook(workdir / "overtime_msc.xlsx", edit)
    settings = {**MSC_OVERTIME, "sheet_names": "TMP, PTM, PTM 2"}
    assert karyawan_07(run(workdir, settings)) == (10, "PERBAIKAN PANEL; LAS PIPA")


# --- "Empty notes use the row above" ---------------------------------------------------------

NO_CARRY = {**MSC_OVERTIME, "empty_notes_use_the_row_above": False}


def keterangan(outputs, name, day):
    [row] = [r for f in outputs.values() for r in rows_as_dicts(f)
             if r["Nama Karyawan"] == name and r["Tanggal"] == day]
    return row["Keterangan"] or ""


def test_ticked_an_empty_note_uses_the_row_above(workdir, run):
    # KARYAWAN 06: row 15 (2026-11-29) LONGSHIFT, row 16 (2026-12-01) emptied
    set_notes(workdir, r16=None)
    outputs = run(workdir, {**MSC_OVERTIME, "empty_notes_use_the_row_above": True})
    assert keterangan(outputs, "KARYAWAN 06", "2026-12-01") == "LONGSHIFT"


def test_a_template_without_the_option_uses_the_row_above(workdir, run):
    set_notes(workdir, r16=None)
    assert keterangan(run(workdir, MSC_OVERTIME), "KARYAWAN 06", "2026-12-01") == "LONGSHIFT"


def test_unticked_an_empty_note_stays_empty(workdir, run):
    set_notes(workdir, r16=None)
    outputs = run(workdir, NO_CARRY)
    assert keterangan(outputs, "KARYAWAN 06", "2026-12-01") == ""
    assert keterangan(outputs, "KARYAWAN 06", "2026-11-29") == "LONGSHIFT"


def test_unticked_a_day_keeps_the_notes_written(workdir, run):
    # KARYAWAN 07's second row on 2026-11-30 has no note of its own
    set_notes(workdir, r19=None)
    assert karyawan_07(run(workdir, NO_CARRY)) == (8, "PERBAIKAN PANEL")
