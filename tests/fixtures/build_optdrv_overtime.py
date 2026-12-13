"""Build the dummy OPTDRV overtime workbook used by the tests.

It copies the two sheets the app reads from the real operator/driver
overtime file (template "OPTDRV kws", overtime_optdrv type): REKAP OPR and
REKAP DRV. One row per employee, header in row 3 (dates F..AJ, AJ is
26 Dec), data from row 4, daily overtime hours in each cell, 0 = none.
The real file fills these cells by formulas from two big source sheets;
here they are plain values, because the app only reads the results.

    python tests/fixtures/build_optdrv_overtime.py

Template settings: employee_id_column 3, employee_name_column 2,
company_code_column 5, data_start_row 4, date_header_row 3,
row_counter_column 1, sheet_names "REKAP DRV, REKAP OPR".

LibreOffice must be installed (see build_msc_attendance.py).
"""

import sys
import tempfile
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

sys.path.insert(0, str(Path(__file__).parent))
from build_msc_attendance import recalculate  # noqa: E402

OUTPUT = Path(__file__).parent / "overtime_optdrv.xlsx"
PERIOD_START = datetime(2026, 11, 26)
DAYS = 31        # F..AJ
FILLED_DAYS = 14  # 26 Nov - 9 Dec have values, later days are empty
HEADER_ROW = 3
DATA_START_ROW = 4
PLACEHOLDER_ROWS = 3  # leftover rows at the bottom: company 0, ID 0, all zeros

# Usual daily hours. Index = day of the period.
NORMAL = [7.5] * FILLED_DAYS

# (id, name, position, company, {day index: hours} changes from NORMAL)
# Day index 0 = 26 Nov, 5 = 1 Dec, 30 = 26 Dec.
SHEETS = {
    "REKAP OPR": ("REKAPAN JAM LEMBUR OPERATOR", [
        ("OBI-94010125", "OPERATOR 01", "OPR. GREADER", "PTM", {3: 17.5, 10: 17.5}),
        ("OBI-94020325", "OPERATOR 02", "OPERATOR DOZER", "TMP", {3: 0, 9: 0}),
        ("OBI-94030625", "OPERATOR 03", "OPERATOR DOZER", "TMP", {i: 11.5 for i in range(0, 14, 2)}),
        ("OBI-94040126", "OPERATOR 04", "OPERATOR EXCA", "PTM", {7: 0}),  # HRIS has 7.5 on 3 Dec
        ("OBI-94050824", "OPERATOR 05", "OPERATOR EXCA", "TMP", {6: 13.5}),  # not in HRIS
        ("OBI-94060225", "OPERATOR 06", "OPERATOR COMPACTOR", "PTM", {12: 9.5, 13: 0}),
    ]),
    "REKAP DRV": ("REKAPAN JAM LEMBUR DRIVER", [
        ("OBI-93010125", "DRIVER 01", "DRIVER DT", "PTM", {5: 17.5}),  # HRIS has 7.5 on 1 Dec
        ("OBI-93020425", "DRIVER 02", "DRIVER DT", "PTM", {0: 13.5, 2: 13.5, 3: 0}),
        ("OBI-93030925", "DRIVER 03", "DRIVER DT", "TMP", {2: 7.5}),  # HRIS has 0 on 28 Nov
        ("OBI-93040126", "DRIVER 04", "DRIVER LV", "TMP", {9: None}),  # blank cell, HRIS 7.5
        ("OBI-93050326", "DRIVER 05", "DRIVER LV", "PTM", {30: 7.5}),  # value on 26 Dec, outside the period
        ("OBI-93060625", "DRIVER 06", "DRIVER WT", "TMP", {4: 5.5, 11: 3.5}),
    ]),
}

BOLD = Font(bold=True)


def fill_sheet(ws, title: str, employees) -> None:
    ws["A1"] = title
    ws["A2"] = "PERIODE 26 NOVEMBER S/D 25 DESEMBER 2026"
    ws["A1"].font = ws["A2"].font = BOLD
    for c, text in enumerate(["No", "NAMA", "ID", "JABATAN", "PT"], start=1):
        ws.cell(HEADER_ROW, c, text)
    ws.cell(HEADER_ROW, 6, PERIOD_START).number_format = "d-mmm"
    for c in range(7, 6 + DAYS):
        prev = ws.cell(HEADER_ROW, c - 1).coordinate
        ws.cell(HEADER_ROW, c, f"={prev}+1").number_format = "d-mmm"
    total_col = 6 + DAYS  # AK
    ws.cell(HEADER_ROW, total_col, "TOTAL ")
    for c in range(1, total_col + 1):
        ws.cell(HEADER_ROW, c).font = BOLD

    rows = [(e[0], e[1], e[2], e[3], e[4]) for e in employees]
    rows += [(0, 0, 0, 0, None)] * PLACEHOLDER_ROWS
    for i, (emp_id, name, position, code, changes) in enumerate(rows, start=1):
        r = HEADER_ROW + i
        for c, value in enumerate([i, name, emp_id, position, code], start=1):
            ws.cell(r, c, value)
        hours = NORMAL if changes is not None else [0] * FILLED_DAYS
        values = dict(enumerate(hours))
        values.update(changes or {})
        for day in range(DAYS):
            if day in values and values[day] is not None:
                ws.cell(r, 6 + day, values[day])
        ws.cell(r, total_col, f"=SUM(F{r}:AJ{r})")
        ws.cell(r, total_col + 1, i)
    ws.freeze_panes = "F4"


def build(path: Path) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    for name, (title, employees) in SHEETS.items():
        fill_sheet(wb.create_sheet(name), title, employees)
    wb.save(path)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / OUTPUT.name
        build(raw)
        recalculate(raw, OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
