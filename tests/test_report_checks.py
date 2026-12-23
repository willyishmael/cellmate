"""Checks that stop a run with a clear message instead of giving wrong numbers.

Each test edits a copy of a sample workbook in its temporary folder.
"""

import json
import logging

import pytest

from conftest import (
    END,
    EXPECTED,
    MSC_ATTENDANCE,
    MSC_OVERTIME,
    OPTDRV_OVERTIME,
    START,
    edit_workbook,
    read_outputs,
    rows_as_dicts,
)
from model.attendance.attendance_comparator import AttendanceComparator
from model.attendance.attendance_extractor import AttendanceExtractor
from model.department_check.department_checker import DepartmentChecker
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime.overtime_extractor import OvertimeExtractor
from model.overtime_optdrv.overtime_optdrv_comparator import OvertimeOptdrvComparator
from model.overtime_optdrv.overtime_optdrv_extractor import OvertimeOptdrvExtractor


def no_outputs(workdir):
    return list(workdir.glob("2026-*")) + list(workdir.glob("2027-*")) == []


def delete_column_with_header(sheet_name, header_row, header):
    def edit(wb):
        ws = wb[sheet_name] if sheet_name else wb.active
        col = next(c.column for c in ws[header_row] if c.value == header)
        ws.delete_cols(col)
    return edit


def set_cell(sheet_name, ref, value):
    def edit(wb):
        ws = wb[sheet_name]
        for rng in [r for r in ws.merged_cells.ranges if ref in r]:
            ws.unmerge_cells(str(rng))
        ws[ref] = value
    return edit


# --- Missing dates ---------------------------------------------------------------

def test_missing_end_date_in_manual_report_stops(workdir):
    with pytest.raises(ValueError) as e:
        AttendanceExtractor().extract(MSC_ATTENDANCE, START, "2027-01-05", str(workdir / "attendance_msc.xlsx"))
    assert 'The manual report (sheet "MSC") has no column for 2027-01-05' in str(e.value)
    assert no_outputs(workdir)


def test_missing_start_and_end_in_optdrv_report_stops(workdir):
    with pytest.raises(ValueError) as e:
        OvertimeOptdrvExtractor().extract(OPTDRV_OVERTIME, "2026-10-01", "2026-10-31", str(workdir / "overtime_optdrv.xlsx"))
    assert "has no column for 2026-10-01 and 2026-10-31" in str(e.value)
    assert no_outputs(workdir)


@pytest.mark.parametrize("comparator, settings, manual, hris, header", [
    (AttendanceComparator, MSC_ATTENDANCE, "attendance_msc.xlsx", "hris_attendance.xlsx", "25/12"),
    (OvertimeComparator, MSC_OVERTIME, "overtime_msc.xlsx", "hris_overtime.xlsx", "25-Dec-2026"),
    (OvertimeOptdrvComparator, OPTDRV_OVERTIME, "overtime_optdrv.xlsx", "hris_overtime_optdrv.xlsx", "25-Dec-2026"),
])
def test_missing_date_in_hris_export_stops(workdir, comparator, settings, manual, hris, header):
    edit_workbook(workdir / hris, delete_column_with_header(None, 1, header))
    with pytest.raises(ValueError) as e:
        comparator().compare(settings, START, END, str(workdir / manual), str(workdir / hris))
    assert "The HRIS export" in str(e.value) and "has no column for 2026-12-25" in str(e.value)
    assert no_outputs(workdir)


def test_period_inside_the_report_still_runs(workdir):
    AttendanceExtractor().extract(MSC_ATTENDANCE, "2026-12-01", "2026-12-05", str(workdir / "attendance_msc.xlsx"))
    outputs = read_outputs(workdir, "2026-12-01 to 2026-12-05 *.xlsx")
    dates = {r["Tanggal"] for f in outputs.values() for r in rows_as_dicts(f)}
    assert dates and min(dates) == "2026-12-01" and max(dates) == "2026-12-05"


# --- Overtime: the ID is the checkpoint ------------------------------------------

def run_overtime(workdir):
    """Run overtime Extract and Compare; return the PTM rows of each."""
    OvertimeExtractor().extract(MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"))
    OvertimeComparator().compare(
        MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"), str(workdir / "hris_overtime.xlsx")
    )
    extract = read_outputs(workdir, "* MSC * Overtime .xlsx")
    compare = read_outputs(workdir, "* MSC * Overtime Comparison .xlsx")
    return extract, compare


def overtime_stops(workdir, message):
    for run in (
        lambda: OvertimeExtractor().extract(MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx")),
        lambda: OvertimeComparator().compare(
            MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"), str(workdir / "hris_overtime.xlsx")
        ),
    ):
        with pytest.raises(ValueError) as e:
            run()
        assert message in str(e.value)
    assert no_outputs(workdir)


def test_first_data_row_without_id_stops(workdir):
    edit_workbook(workdir / "overtime_msc.xlsx", set_cell("PTM", "C9", None))
    overtime_stops(workdir, 'The overtime report (sheet "PTM") has no ID in its first data row (row 9, column C)')


def test_wrong_data_start_row_stops(workdir):
    # Row 10 is the second row of the first employee's block
    settings = {**MSC_OVERTIME, "data_start_row": "10"}
    with pytest.raises(ValueError) as e:
        OvertimeExtractor().extract(settings, START, END, str(workdir / "overtime_msc.xlsx"))
    assert "has no ID in its first data row (row 10, column C)" in str(e.value)


def test_name_without_id_stops(workdir):
    edit_workbook(workdir / "overtime_msc.xlsx", set_cell("PTM", "C18", None))  # KARYAWAN 07
    overtime_stops(workdir, 'The overtime report (sheet "PTM") has KARYAWAN 07 in row 18 but no ID in column C')


def test_entry_on_second_row_of_block_goes_to_that_employee(workdir):
    # KARYAWAN 02's block (rows 11-14) has no entries; add one on its second row
    def edit(wb):
        ws = wb["PTM"]
        ws["F12"], ws["G12"], ws["J12"], ws["K12"] = "2026-12-03", "SIANG", "2(X2)", 4
    edit_workbook(workdir / "overtime_msc.xlsx", edit)
    for outputs in run_overtime(workdir):
        [ptm] = [rows for name, rows in outputs.items() if " PTM " in name]
        [row] = [r for r in rows_as_dicts(ptm) if r["Tanggal"] == "2026-12-03" and r["Overtime"] == 4]
        assert (row["Employee ID"], row["Nama Karyawan"]) == ("OBI-90021223", "KARYAWAN 02")


def test_keterangan_is_not_carried_to_the_next_employee(workdir):
    # KARYAWAN 02 (rows 11-14) gets an entry with no Keterangan. The employee above,
    # KARYAWAN 03, has "PERBAIKAN PIPA", which must not carry over.
    # KARYAWAN 06's second entry (row 16) loses its Keterangan: it still takes
    # "LONGSHIFT" from their own first row, as before.
    def edit(wb):
        ws = wb["PTM"]
        ws["F12"], ws["G12"], ws["J12"], ws["K12"] = "2026-12-03", "SIANG", "2(X2)", 4
    edit_workbook(workdir / "overtime_msc.xlsx", edit)
    edit_workbook(workdir / "overtime_msc.xlsx", set_cell("PTM", "M16", None))

    for outputs in run_overtime(workdir):
        [ptm] = [rows for name, rows in outputs.items() if " PTM " in name]
        rows = rows_as_dicts(ptm)
        [new] = [r for r in rows if r["Nama Karyawan"] == "KARYAWAN 02"]
        assert new["Keterangan"] is None
        [same] = [r for r in rows if r["Nama Karyawan"] == "KARYAWAN 06" and r["Tanggal"] == "2026-12-01"]
        assert same["Keterangan"] == "LONGSHIFT"


def expected_rows(name):
    return json.loads((EXPECTED / f"{name}.json").read_text())


def test_sloppy_no_column_and_merges_still_run(workdir):
    # Clear the NO column and every merge on it, and number the rest out of order
    def edit(wb):
        ws = wb["PTM"]
        for rng in [r for r in ws.merged_cells.ranges if r.min_col == 2 and r.max_col == 2 and r.min_row >= 9]:
            ws.unmerge_cells(str(rng))
        for row in range(9, 36):
            ws.cell(row=row, column=2).value = None
        ws["B18"], ws["B9"] = 1, 99
    edit_workbook(workdir / "overtime_msc.xlsx", edit)
    extract, compare = run_overtime(workdir)
    assert extract == expected_rows("overtime_extract_msc")
    assert compare == expected_rows("overtime_compare_msc")


def test_name_repeated_on_every_row_still_runs(workdir):
    for ref in ("D16", "D17"):
        edit_workbook(workdir / "overtime_msc.xlsx", set_cell("PTM", ref, "KARYAWAN 06"))
    extract, compare = run_overtime(workdir)
    assert extract == expected_rows("overtime_extract_msc")
    assert compare == expected_rows("overtime_compare_msc")


def test_sheet_with_no_data_still_runs(workdir, caplog):
    def edit(wb):
        ws = wb["TMP"]
        for rng in [r for r in ws.merged_cells.ranges if r.min_row >= 9]:
            ws.unmerge_cells(str(rng))
        for row in ws.iter_rows(min_row=9, max_row=23):
            for cell in row:
                cell.value = None
    edit_workbook(workdir / "overtime_msc.xlsx", edit)
    with caplog.at_level(logging.INFO):
        extract, _ = run_overtime(workdir)
    assert [name for name in extract if " TMP " in name] == []  # no data, so no file
    assert [name for name in extract if " PTM " in name]
    assert "TMP: no data from 2026-11-26 to 2026-12-25, so no file was saved." in caplog.messages


# --- Attendance: ID without a name ------------------------------------------------

def test_attendance_row_without_name_stops(workdir):
    edit_workbook(workdir / "attendance_msc.xlsx", set_cell("MSC", "C7", None))  # KARYAWAN 03
    message = 'The manual report (sheet "MSC") has an ID with no name in row 7 (column C)'
    with pytest.raises(ValueError) as e:
        AttendanceExtractor().extract(MSC_ATTENDANCE, START, END, str(workdir / "attendance_msc.xlsx"))
    assert message in str(e.value)
    with pytest.raises(ValueError) as e:
        AttendanceComparator().compare(
            MSC_ATTENDANCE, START, END, str(workdir / "attendance_msc.xlsx"), str(workdir / "hris_attendance.xlsx")
        )
    assert message in str(e.value)
    assert no_outputs(workdir)


def test_ignored_row_without_name_is_skipped(workdir):
    # Row 5 is the manager, who is on the ignore list
    edit_workbook(workdir / "attendance_msc.xlsx", set_cell("MSC", "C5", None))
    AttendanceExtractor().extract(MSC_ATTENDANCE, START, END, str(workdir / "attendance_msc.xlsx"))
    assert read_outputs(workdir, "* MSC * Attendance .xlsx") == expected_rows("attendance_extract_msc")


# --- Overtime Extract: sheets left out ----------------------------------------------

def test_overtime_extract_with_one_company_ticked(workdir):
    """The report has TMP and PTM sheets; with only PTM ticked, only PTM is saved."""
    settings = {**MSC_OVERTIME, "company_codes": {"PM": False, "PTM": True, "TMP": False}}
    OvertimeExtractor().extract(settings, START, END, str(workdir / "overtime_msc.xlsx"))
    outputs = read_outputs(workdir, "* MSC * Overtime .xlsx")
    expected = {name: rows for name, rows in expected_rows("overtime_extract_msc").items() if " PTM " in name}
    assert outputs == expected


def test_overtime_extract_skips_a_sheet_without_a_company_code(workdir):
    edit_workbook(workdir / "overtime_msc.xlsx", lambda wb: wb.create_sheet("LAIN", 0))
    settings = {**MSC_OVERTIME, "sheet_names": "LAIN, TMP, PTM"}
    OvertimeExtractor().extract(settings, START, END, str(workdir / "overtime_msc.xlsx"))
    assert read_outputs(workdir, "* MSC * Overtime .xlsx") == expected_rows("overtime_extract_msc")


# --- Overtime: a ticked company with no sheet ---------------------------------------
# Also in the Department Check: its HRIS overtime would show as not in the reports

def no_sheet_warnings(caplog):
    return [m for m in caplog.messages if "is ticked, but" in m]


@pytest.mark.parametrize("job", ["extract", "compare", "department"])
def test_a_ticked_company_with_no_sheet_is_warned(workdir, caplog, job):
    with caplog.at_level(logging.WARNING):
        run_overtime_job(workdir, job, MSC_OVERTIME)
    assert no_sheet_warnings(caplog) == [
        "Overtime report: PM is ticked, but none of the sheets read (TMP, PTM) is a PM sheet. "
        "The company comes from the sheet name."]


@pytest.mark.parametrize("job", ["extract", "compare", "department"])
def test_companies_with_a_sheet_arent_warned(workdir, caplog, job):
    settings = {**MSC_OVERTIME, "company_codes": {"PM": False, "PTM": True, "TMP": True}}
    with caplog.at_level(logging.WARNING):
        run_overtime_job(workdir, job, settings)
    assert no_sheet_warnings(caplog) == []


def test_a_ticked_company_whose_sheet_isnt_read_is_warned(workdir, caplog):
    settings = {**MSC_OVERTIME, "sheet_names": "PTM"}
    with caplog.at_level(logging.WARNING):
        run_overtime_job(workdir, "extract", settings)
    assert [m.split(" is ticked")[0] for m in no_sheet_warnings(caplog)] == ["Overtime report: PM", "Overtime report: TMP"]
    assert "none of the sheets read (PTM) is a TMP sheet" in no_sheet_warnings(caplog)[1]


def test_no_sheet_read_is_warned(workdir, caplog):
    settings = {**MSC_OVERTIME, "sheet_names": "NOV", "company_codes": {"PM": False, "PTM": True, "TMP": False}}
    with caplog.at_level(logging.WARNING):
        run_overtime_job(workdir, "extract", settings)
    assert no_sheet_warnings(caplog) == ["Overtime report: PTM is ticked, but no sheet was read."]


def run_overtime_job(workdir, job, settings):
    if job == "extract":
        OvertimeExtractor().extract(settings, START, END, str(workdir / "overtime_msc.xlsx"))
    elif job == "compare":
        OvertimeComparator().compare(settings, START, END, str(workdir / "overtime_msc.xlsx"),
                                     str(workdir / "hris_overtime.xlsx"))
    else:
        DepartmentChecker().check(MSC_ATTENDANCE, settings, None, START, END, str(workdir / "attendance_msc.xlsx"),
                                  str(workdir / "overtime_msc.xlsx"), None, str(workdir / "hris_overtime.xlsx"))
