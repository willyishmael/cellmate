"""OPTDRV overtime Extract and Compare on the operator/driver sample workbooks.

The named checks record what the app does today, bugs included.
"""

from conftest import END, OPTDRV_OVERTIME, START, read_outputs, rows_as_dicts
from model.overtime_optdrv.overtime_optdrv_comparator import OvertimeOptdrvComparator
from model.overtime_optdrv.overtime_optdrv_extractor import OvertimeOptdrvExtractor


def compare(workdir):
    OvertimeOptdrvComparator().compare(
        OPTDRV_OVERTIME, START, END,
        str(workdir / "overtime_optdrv.xlsx"), str(workdir / "hris_overtime_optdrv.xlsx"),
    )
    return read_outputs(workdir, "* OPTDRV * Overtime Optdrv Comparison .xlsx")


def find(outputs, emp_id, day=None):
    rows = [r for f in outputs.values() for r in rows_as_dicts(f)]
    return [r for r in rows if r["Employee ID"] == emp_id and (day is None or r["Tanggal"] == day)]


def test_extract(workdir, check_expected):
    OvertimeOptdrvExtractor().extract(OPTDRV_OVERTIME, START, END, str(workdir / "overtime_optdrv.xlsx"))
    outputs = read_outputs(workdir, "* OPTDRV * Overtime Optdrv .xlsx")
    check_expected("overtime_optdrv_extract", outputs)


def test_compare(workdir, check_expected):
    outputs = compare(workdir)
    check_expected("overtime_optdrv_compare", outputs)


def test_compare_planted_differences(workdir):
    outputs = compare(workdir)

    def values(emp_id, day):
        [row] = find(outputs, emp_id, day)
        return row["Manual"], row["HRIS"], row["Difference"]

    assert values("OBI-93010125", "2026-12-01") == (17.5, 7.5, 10)
    assert values("OBI-93030925", "2026-11-28") == (7.5, 0, 7.5)
    assert values("OBI-94040126", "2026-12-03") == (0, 7.5, -7.5)

    # Blank manual cell, 7.5 in HRIS: listed with Manual empty, Difference 0 - HRIS,
    # and the fixed status and clock times
    assert values("OBI-93040126", "2026-12-05") == (None, 7.5, -7.5)
    [row] = find(outputs, "OBI-93040126", "2026-12-05")
    assert (row["Status"], row["Overtime"], row["Time In"], row["Time Out"]) == ("Hadir (H)", None, "07:00", "19:00")

    # Blank on both sides: not listed (DRIVER 04 on 20/12, after the HRIS export)
    assert find(outputs, "OBI-93040126", "2026-12-20") == []

    # Employee missing from HRIS: every listed day has HRIS 0
    rows = find(outputs, "OBI-94050824")
    assert rows and all(r["HRIS"] == 0 for r in rows)

    # Employees outside the OPTDRV report are left out
    assert find(outputs, "OBI-90030626") == []
    assert find(outputs, "OBI-95020325") == []
