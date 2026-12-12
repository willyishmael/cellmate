"""Build the dummy MSC overtime workbook used by the tests.

It copies the layout of the real MSC overtime file (template "MSC kws",
overtime type): sheets PTM and TMP, headers in rows 7-8, data from row 9,
one merged block per employee. Names and IDs are fake and come from
build_msc_attendance.py. Run it again after a layout change:

    python tests/fixtures/build_msc_overtime.py

Template settings: employee_id_column 3, data_start_row 9,
row_counter_column 11, sheet_names "TMP, PTM".

LibreOffice must be installed (see build_msc_attendance.py).

Wrong-data scenarios are marked in BLOCKS. build_hris_overtime.py builds the
matching HRIS export, with its own differences.
"""

import sys
import tempfile
from datetime import datetime, time
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side

sys.path.insert(0, str(Path(__file__).parent))
from build_msc_attendance import EMPLOYEES, recalculate  # noqa: E402

OUTPUT = Path(__file__).parent / "overtime_msc.xlsx"
DATA_START_ROW = 9
YEAR = 2026

EMP = {e[1]: e for e in EMPLOYEES}  # name -> (id, name, position, code, ...)

# Entry: (date "DD/MM", shift, start "HH:MM", hours text in J, notes, extras)
# extras: {"end": "HH:MM"} types a wrong end time in I over the formula,
#         {"total": n} types a wrong total in K over the formula.
# Block: (employee name, rows in the block, entries)
BLOCKS = {
    "PTM": [
        ("KARYAWAN 03", 2, [("07/12", "SIANG", "18:00", "2(X2)", "PERBAIKAN PIPA", {})]),
        ("KARYAWAN 02", 4, []),  # block with no overtime
        ("KARYAWAN 06", 3, [
            ("29/11", "MALAM", "13:00", "5(X2)", "LONGSHIFT", {}),
            ("01/12", "SIANG", "18:00", "3(X2)", "PASANG LAMPU", {}),  # HRIS has 8
        ]),
        ("KARYAWAN 07", 3, [  # two rows on one day, summed to 8
            ("30/11", "SIANG", "18:00", "2(X2)", "PERBAIKAN PANEL", {}),
            ("30/11", "MALAM", "06:00", "2(X2)", "PERBAIKAN PANEL", {}),
        ]),
        ("KARYAWAN 08", 2, [("03/12", "SIANG", "18:00", "4(X2)", "TARIK KABEL", {})]),  # HRIS 0
        ("KARYAWAN 09", 2, [  # end time typed by hand, 1 hour too late
            ("02/12", "SIANG", "18:00", "3(X2)", "TARIK KABEL", {"end": "22:00"}),
        ]),
        ("KARYAWAN 10", 2, [  # total typed by hand: 4 instead of 6
            ("04/12", "SIANG", "18:00", "3(X2)", "BONGKAR SCAFFOLDING", {"total": 4}),
        ]),
        ("KARYAWAN 12", 2, [  # no multiplier, so K is 0 and the row is dropped
            ("05/12", "SIANG", "18:00", "3", "COR LANTAI", {}),
        ]),
        ("KARYAWAN 13", 3, [
            ("06/12", "SIANG", "18:00", "2(X2)", "COR LANTAI", {}),
            ("26/12", "SIANG", "18:00", "2(X2)", "SALAH PERIODE", {}),  # outside the period
        ]),
        ("KARYAWAN 16", 2, [("28/11", "SIANG", "18:00", "4(X2)", "LAS PAGAR", {})]),  # not in HRIS
        ("KARYAWAN 17", 2, [("08/12", "MALAM", "06:00", "2(X2)", "PLESTER DINDING", {})]),
    ],
    "TMP": [
        ("KARYAWAN 04", 3, [
            ("27/11", "SIANG", "18:00", "3(X2)", "GANTI KRAN", {}),
            ("02/12", "MALAM", "06:00", "2(X2)", "GANTI KRAN", {}),
        ]),
        ("KARYAWAN 05", 4, [
            ("01/12", "SIANG", "18:00", "2(X2)", "SERVIS GENSET", {}),
            ("02/12", "SIANG", "18:00", "2(X2)", "SERVIS GENSET", {}),
            ("03/12", "SIANG", "18:00", "2(X2)", "SERVIS GENSET", {}),  # HRIS has 2
        ]),
        ("KARYAWAN 11", 2, []),
        ("KARYAWAN 14", 2, [("29/11", "SIANG", "18:00", "2(X2)", "BONGKAR MUAT", {})]),
        ("KARYAWAN 15", 2, [("06/12", "SIANG", "18:00", "4(X2)", "BONGKAR MUAT", {})]),  # HRIS 10
        ("KARYAWAN 18", 2, [("30/11", "MALAM", "06:00", "3(X2)", "PENGECATAN", {})]),
    ],
}

END_FORMULA = '=IFERROR(H{r}+TIME(LEFT(J{r},FIND("(",J{r})-1),0,0),"")'
TOTAL_FORMULA = (
    '=IFERROR(LEFT(J{r},FIND("(",J{r})-1)'
    '*MID(J{r},FIND("X",J{r})+1,FIND(")",J{r})-FIND("X",J{r})-1),0)'
)
DATE_FORMAT = "[$-409]d\\-mmm\\-yyyy;@"
TIME_FORMAT = "h:mm;@"
WIDTHS = dict(zip("ABCDEFGHIJKLM", [3.2, 6.5, 19.2, 27.8, 23.2, 18.8, 12.8, 11.8, 13, 10, 8.2, 13.2, 44.5]))

THIN = Side(style="thin")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
BOLD = Font(bold=True)


def to_date(ddmm: str) -> datetime:
    day, month = map(int, ddmm.split("/"))
    return datetime(YEAR, month, day)


def to_time(hhmm: str) -> time:
    h, m = map(int, hhmm.split(":"))
    return time(h, m)


def header(ws) -> None:
    for c, w in WIDTHS.items():
        ws.column_dimensions[c].width = w
    ws["B4"] = "JAM LEMBUR MSC"
    ws["B5"] = "Periode 26 November - 25 Desember 2026"
    for r in (4, 5):
        ws.merge_cells(f"B{r}:M{r}")
        ws[f"B{r}"].font = BOLD
        ws[f"B{r}"].alignment = CENTER
    for c, text in zip("BCDEF", ["NO", "ID", "NAMA", "JABATAN", "TANGGAL"]):
        ws[f"{c}7"] = text
        ws.merge_cells(f"{c}7:{c}8")
    ws["G7"] = "JAM LEMBUR"
    ws.merge_cells("G7:I7")
    for c, text in zip("GHI", ["SHIFT", "MULAI", "SELESAI"]):
        ws[f"{c}8"] = text
    ws["J7"] = "TOTAL JAM"
    ws.merge_cells("J7:L8")
    ws["M7"] = "KETERANGAN"
    ws.merge_cells("M7:M8")
    for row in ws["B7:M8"]:
        for cell in row:
            cell.font = BOLD
            cell.alignment = CENTER
            cell.border = BOX


def fill_sheet(ws, blocks) -> None:
    header(ws)
    r = DATA_START_ROW
    for no, (name, size, entries) in enumerate(blocks, start=1):
        emp_id, _, position, *_ = EMP[name]
        first, last = r, r + size - 1
        ws.cell(first, 2, no)
        ws.cell(first, 3, emp_id)
        ws.cell(first, 4, name)
        ws.cell(first, 5, position)
        ws.cell(first, 12, f"=SUM(K{first}:K{last})")
        for col in "BCDEL":
            if size > 1:
                ws.merge_cells(f"{col}{first}:{col}{last}")
        for row in range(first, last + 1):
            ws.cell(row, 9, END_FORMULA.format(r=row))
            ws.cell(row, 11, TOTAL_FORMULA.format(r=row))
        for row, (ddmm, shift, start, hours, notes, extras) in zip(range(first, last + 1), entries):
            ws.cell(row, 6, to_date(ddmm))
            ws.cell(row, 7, shift)
            ws.cell(row, 8, to_time(start))
            ws.cell(row, 10, hours)
            ws.cell(row, 13, notes)
            if "end" in extras:
                ws.cell(row, 9, to_time(extras["end"]))
            if "total" in extras:
                ws.cell(row, 11, extras["total"])
        for row in range(first, last + 1):
            ws.cell(row, 6).number_format = DATE_FORMAT
            ws.cell(row, 8).number_format = TIME_FORMAT
            ws.cell(row, 9).number_format = TIME_FORMAT
            for c in range(2, 14):
                ws.cell(row, c).border = BOX
                if c != 13:
                    ws.cell(row, c).alignment = CENTER
        r = last + 1

    # Footer: grand total, then signatures.
    ws.cell(r, 2, "TOTAL JAM")
    ws.merge_cells(start_row=r, start_column=2, end_row=r + 1, end_column=9)
    ws.cell(r, 10, f"=SUM(L{DATA_START_ROW}:L{r - 1})")
    ws.merge_cells(start_row=r, start_column=10, end_row=r + 1, end_column=12)
    ws.cell(r, 13, "JAM")
    for c in (2, 10, 13):
        ws.cell(r, c).font = BOLD
        ws.cell(r, c).alignment = CENTER
    r += 3
    ws.cell(r, 2, "Dibuat,")
    ws.cell(r, 4, "Diketahui,")
    ws.cell(r, 9, "Disetujui,")
    r += 4
    ws.cell(r, 2, "ADMIN MSC")
    ws.cell(r, 4, "SPV MSC")
    ws.cell(r, 9, "MANAGER MSC")
    r += 1
    ws.cell(r, 2, "Admin")
    ws.cell(r, 4, "Supervisor")
    ws.cell(r, 9, "Manager")


def build(path: Path) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    for title, blocks in BLOCKS.items():
        fill_sheet(wb.create_sheet(title), blocks)
    wb.save(path)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / OUTPUT.name
        build(raw)
        recalculate(raw, OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
