"""Build the dummy HRIS overtime export used by the tests.

It copies the layout of the real HRIS export (sheet "Rekap Lembur") after
William deletes the title rows above the header by hand: headers in row 1,
data from row 2, one column per date as text
"DD-Mon-YYYY" from column H, total in the last column. Values are total
hours (hours x multiplier), 0 means none. PTM and TMP are combined in one
file, as William does by hand.

    python tests/fixtures/build_hris_overtime.py

Most values match overtime_msc.xlsx. DIFFERENCES lists the planted ones.
"""

import sys
from datetime import timedelta
from pathlib import Path

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).parent))
from build_msc_attendance import EMPLOYEES, PERIOD_START  # noqa: E402
from build_msc_overtime import BLOCKS, to_date  # noqa: E402

OUTPUT = Path(__file__).parent / "hris_overtime.xlsx"
DAYS = 30  # 26 Nov - 25 Dec
HEADER_ROW = 1  # the export puts it in row 6, under titles that are deleted
FIRST_DATE_COL = 8  # H

EMP = {e[1]: e for e in EMPLOYEES}

# (employee name, "DD/MM") -> HRIS total, replacing the manual value.
DIFFERENCES = {
    ("KARYAWAN 06", "01/12"): 8,   # manual 6
    ("KARYAWAN 08", "03/12"): 0,   # manual 8
    ("KARYAWAN 10", "04/12"): 6,   # manual total typed as 4
    ("KARYAWAN 12", "05/12"): 6,   # manual "3" without multiplier is dropped
    ("KARYAWAN 17", "09/12"): 6,   # HRIS only, no manual entry
    ("KARYAWAN 05", "03/12"): 2,   # manual 4
    ("KARYAWAN 15", "06/12"): 10,  # manual 8
}
MISSING_FROM_HRIS = {"KARYAWAN 16"}
DUPLICATED = "KARYAWAN 03"  # the real export has one ID listed twice

# Employees of other departments, to check that the compare ignores them.
OTHERS = [
    ("OBI-95010125", "KARYAWAN LAIN 01", "OPERATOR", "PTM", {"27/11": 6, "28/11": 4}),
    ("OBI-95020325", "KARYAWAN LAIN 02", "DRIVER", "TMP", {"03/12": 8}),
    ("TMPWNI-9000002", "KARYAWAN LAIN 03", "HELPER", "TMP", {}),
]
SITE = {"PTM": "Site Obi", "TMP": "Site Obi"}


def manual_totals() -> dict[str, dict[str, float]]:
    """Total per employee and day, as the manual report should show it."""
    totals: dict[str, dict[str, float]] = {}
    for blocks in BLOCKS.values():
        for name, _, entries in blocks:
            days = totals.setdefault(name, {})
            for ddmm, _, _, hours, _, _ in entries:
                if "(X" not in hours:
                    continue
                n, mult = hours.rstrip(")").split("(X")
                days[ddmm] = days.get(ddmm, 0) + int(n) * int(mult)
    return totals


def build(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Rekap Lembur"
    dates = [PERIOD_START + timedelta(days=i) for i in range(DAYS)]
    keys = [d.strftime("%d/%m") for d in dates]

    rows = []
    totals = manual_totals()
    for code, blocks in BLOCKS.items():
        for name, _, _ in blocks:
            if name in MISSING_FROM_HRIS:
                continue
            emp_id, _, position, *_ = EMP[name]
            days = dict(totals.get(name, {}))
            for (who, ddmm), value in DIFFERENCES.items():
                if who == name:
                    days[ddmm] = value
            rows.append((emp_id, name, position, code, days))
            if name == DUPLICATED:
                rows.append(rows[-1])
    rows += OTHERS

    head = ["No", "NAMA", "ID", "JABATAN", "SITE", "DEPARTEMEN", "HARI LEMBUR"]
    head += [d.strftime("%d-%b-%Y") for d in dates] + ["TOTAL JAM LEMBUR"]
    for c, text in enumerate(head, start=1):
        ws.cell(HEADER_ROW, c, text)

    for i, (emp_id, name, position, code, days) in enumerate(rows, start=1):
        values = [days.get(k, 0) for k in keys]
        dept = "MSC" if name.startswith("KARYAWAN ") and "LAIN" not in name else "PROD"
        line = [i, name, emp_id, position, SITE[code], dept, sum(1 for v in values if v)]
        line += values + [sum(values)]
        for c, value in enumerate(line, start=1):
            ws.cell(HEADER_ROW + i, c, value)
    wb.save(path)


def main() -> None:
    build(OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
