"""Overtime Extract and Compare on the MSC sample workbooks.

The named checks record what the app does today, bugs included.
"""

from conftest import END, MSC_OVERTIME, START, read_outputs, rows_as_dicts
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime.overtime_extractor import OvertimeExtractor


def compare_msc(workdir):
    OvertimeComparator().compare(
        MSC_OVERTIME, START, END,
        str(workdir / "overtime_msc.xlsx"), str(workdir / "hris_overtime.xlsx"),
    )
    return read_outputs(workdir, "* MSC * Overtime Comparison .xlsx")


def find(outputs, name, day=None):
    rows = [r for f in outputs.values() for r in rows_as_dicts(f)]
    return [r for r in rows if r["Nama Karyawan"] == name and (day is None or r["Tanggal"] == day)]


def test_extract_msc(workdir, check_expected):
    OvertimeExtractor().extract(MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"))
    outputs = read_outputs(workdir, "* MSC * Overtime .xlsx")
    check_expected("overtime_extract_msc", outputs)


def test_compare_msc(workdir, check_expected):
    outputs = compare_msc(workdir)
    check_expected("overtime_compare_msc", outputs)


def test_compare_msc_planted_differences(workdir):
    outputs = compare_msc(workdir)

    def values(name, day):
        [row] = find(outputs, name, day)
        return row["Manual"], row["HRIS"], row["Difference"]

    assert values("KARYAWAN 06", "2026-12-01") == (6, 8, -2)
    assert values("KARYAWAN 08", "2026-12-03") == (8, 0, 8)
    assert values("KARYAWAN 10", "2026-12-04") == (4, 6, -2)  # total typed as 4
    assert values("KARYAWAN 05", "2026-12-03") == (4, 2, 2)
    assert values("KARYAWAN 15", "2026-12-06") == (8, 10, -2)

    # Employee missing from HRIS: HRIS shows 0
    assert values("KARYAWAN 16", "2026-11-28") == (8, 0, 8)

    # Manual "3" without a multiplier is dropped, so the HRIS value is not listed
    assert find(outputs, "KARYAWAN 12", "2026-12-05") == []

    # HRIS only, no manual entry: not listed (the compare is one way)
    assert find(outputs, "KARYAWAN 17", "2026-12-09") == []

    # Other departments' employees are left out
    assert find(outputs, "KARYAWAN LAIN 01") == []
