"""Attendance Extract and Compare on the MSC and PROD sample workbooks.

The named checks record what the app does today, bugs included. Comments
marked "PR 2" are expected to change when those bugs are fixed.
"""

from conftest import (
    END,
    MSC_ATTENDANCE,
    OPTDRV_ATTENDANCE,
    PROD_ATTENDANCE,
    START,
    read_outputs,
    rows_as_dicts,
)
from model.attendance.attendance_comparator import AttendanceComparator
from model.attendance.attendance_extractor import AttendanceExtractor


def compare_msc(workdir):
    AttendanceComparator().compare(
        MSC_ATTENDANCE, START, END,
        str(workdir / "attendance_msc.xlsx"), str(workdir / "hris_attendance.xlsx"),
    )
    return read_outputs(workdir, "* MSC * Attendance Comparison .xlsx")


def find(outputs, emp_id, day=None):
    rows = [r for f in outputs.values() for r in rows_as_dicts(f)]
    return [r for r in rows if r["Employee ID"] == emp_id and (day is None or r["Tanggal"] == day)]


def test_extract_msc(workdir, check_expected):
    AttendanceExtractor().extract(MSC_ATTENDANCE, START, END, str(workdir / "attendance_msc.xlsx"))
    outputs = read_outputs(workdir, "* MSC * Attendance .xlsx")
    check_expected("attendance_extract_msc", outputs)


def test_extract_prod(workdir, check_expected):
    AttendanceExtractor().extract(PROD_ATTENDANCE, START, END, str(workdir / "attendance_prod.xlsx"))
    outputs = read_outputs(workdir, "* PROD * Attendance .xlsx")
    check_expected("attendance_extract_prod", outputs)


def test_extract_optdrv_time_off_only(workdir, check_expected):
    AttendanceExtractor().extract(OPTDRV_ATTENDANCE, START, END, str(workdir / "attendance_prod.xlsx"))
    outputs = read_outputs(workdir, "* OPTDRV * Attendance .xlsx")
    check_expected("attendance_extract_optdrv", outputs)
    statuses = {r["Status"] for f in outputs.values() for r in rows_as_dicts(f)}
    assert "Hadir (H)" not in statuses


def test_compare_msc(workdir, check_expected):
    outputs = compare_msc(workdir)
    check_expected("attendance_compare_msc", outputs)


def test_compare_msc_planted_differences(workdir):
    outputs = compare_msc(workdir)

    # H in the report, S in HRIS
    [row] = find(outputs, "OBI-90080825", "2026-11-27")
    assert (row["Manual"], row["HRIS"]) == ("Hadir (H)", "Sakit (S)")

    # OFF in the report, A in HRIS
    [row] = find(outputs, "OBI-91150326", "2026-12-05")
    assert (row["Manual"], row["HRIS"]) == ("OFF", "Alpa (A)")

    # S in the report, H in HRIS
    [row] = find(outputs, "OBI-90040326", "2026-12-02")
    assert (row["Manual"], row["HRIS"]) == ("Sakit (S)", "Hadir (H)")

    # Filled in the report, not uploaded to HRIS
    [row] = find(outputs, "OBI-91120325", "2026-12-01")
    assert (row["Manual"], row["HRIS"]) == ("Hadir (H)", None)

    # Employee missing from HRIS: every day has an empty HRIS value
    rows = find(outputs, "OBI-91141125")
    assert rows and all(r["HRIS"] is None for r in rows)

    # Blank in the report, filled in HRIS: listed with Manual empty
    [row] = find(outputs, "OBI-90030626", "2026-12-11")
    assert (row["Manual"], row["HRIS"], row["Difference"]) == (None, "Cuti (C)", False)
    assert (row["Status"], row["Overtime"], row["Time In"], row["Time Out"]) == (None, None, None, None)

    # Blank on both sides (days after the HRIS export): not listed
    assert find(outputs, "OBI-90021223", "2026-12-20") == []

    # Ignored ID and other departments' employees are left out
    assert find(outputs, "OBI-90010124") == []
    assert find(outputs, "OBI-95010125") == []


def test_compare_msc_difference_column(workdir):
    outputs = compare_msc(workdir)

    # PR 2: Difference is TRUE when the values match, the opposite of its name.
    [row] = find(outputs, "OBI-90021223", "2026-11-26")
    assert (row["Manual"], row["HRIS"], row["Difference"]) == ("Hadir (H)", "Hadir (H)", True)

    [row] = find(outputs, "OBI-90080825", "2026-11-27")
    assert row["Difference"] is False
