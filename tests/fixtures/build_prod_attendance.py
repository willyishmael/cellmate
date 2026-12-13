"""Build the dummy PROD attendance workbook used by the tests.

It copies the layout of the real PROD department file, which needs two
templates: "PROD kws" reads ABSEN PENGAWAS & CHEKER, and "OPTDRV kws" reads
the DRIVER and OPERATOR sheets. Names, IDs and codes are fake. Run it again
after a layout change (LibreOffice required, see build_msc_attendance.py):

    python tests/fixtures/build_prod_attendance.py

In the real OPTDRV sheets the day cells are formulas pointing to another
workbook. Here they are plain values: "H", or a cek ("CEK", "cek", "Cek")
when the timesheet is missing. Leftover formula rows (ID 0) are kept too.
"""

import tempfile
from datetime import datetime, time
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter as col

from build_msc_attendance import recalculate

OUTPUT = Path(__file__).parent / "attendance_prod.xlsx"

PERIOD_START = datetime(2026, 11, 26)
FIRST_DATE_COL = 6  # F; dates run F..AJ (26/11 to 26/12), data filled to 10/12
LAST_DATE_COL = 36  # AJ
DATA_START_ROW = 6

# "X" in a code string = a cek cell. The real formulas use a different casing per column.
CEK_BY_COLUMN = {"G": "cek", "J": "Cek"}  # every other column: "CEK"

# (name, position, ID, company code, codes from 26 Nov)
DRIVERS = [
    ("DRIVER 01", "DRIVER DT", "OBI-96010125", "PTM", "H H H OFF H H H H H H H H H H H"),
    ("DRIVER 02", "DRIVER DT", "OBI-96020325", "PTM", "H X H H X H H H H H OFF H H X X"),
    ("DRIVER 03", "DRIVER DT", "OBI-9603221", "TMP", "H H H OFF H I H H H H H H H H H"),
    ("DRIVER 04", "DRIVER DT", "OBI-96040624", "TMP", "H H SKORS SKORS H H H OFF H H H H H H X"),
    ("DRIVER 05", "DRIVER DT", "OBI-96050826", "TMP", "HC HC HC HC HC HC HC HC HC HC HC HC HC HC HC"),
    ("DRIVER 06", "DRIVER DT", "OBI-96061125", "PTM", "H H S S H H H H OFF H A H H H H"),
]
OPERATORS = [
    ("OPERATOR 01", "OPR.EXCAVATOR", "OBI-97010121", "PTM", "H H H H H H H H H H OFF H H H H"),
    ("OPERATOR 02", "OPR.EXCAVATOR", "OBI-97020225", "TMP", "H H H OFF H H H H H H H H H H X"),
    ("OPERATOR 03", "OPERATOR DOZER", "OBI-9703622", "TMP", "X X X X H H H H H H H OFF H H H"),
    ("OPERATOR 04", "OPR. GREADER", "OBI-97040524", "PTM", "H H DLK DLK H H OFF H H H H H H H H"),
    ("OPERATOR 05", "OPERATOR DOZER", "OBI-97050925", "TMP", "H H H H H HC HC HC HC HC HC HC HC H H"),
    ("OPERATOR 06", "OPR.EXCAVATOR", "OBI-97061226", "PTM", "S H H H H I H H H H H OFF H H A"),
]
# (ID, name, position, company code, codes from 26 Nov)
SUPERVISORS = [
    ("OBI-98010224", "PENGAWAS 01", "MANAGER PRODUKSI", "PTM", "H H H OFF H H H H H H H H H H H"),
    ("OBI-98020622", "PENGAWAS 02", "FOREMAN", "TMP", "HM HM HM OFF H H H H H H H HM HM HM HM"),
    ("OBI-9803121", "PENGAWAS 03", "FOREMAN", "PTM", "H H H H S HM HM HM HM HM OFF H H H H"),
    ("OBI-98040326", "CHECKER 01", "CHECKER", "TMP", "HC HC HC HC HC HC HC HC HC HC HC HC HC HC HC"),
    ("OBI-98050225", "CHECKER 02", "CHECKER", "PTM", "H H I H H H OFF HM HM HM HM HM HM HM A"),
    ("OBI-98060623", "DRIVER LV 01", "DRIVER LV", "PTM", "HM HM HM HM H H H H OFF H H DLK DLK H H"),
    ("OBI-98070124", "SPV 01", "SPV PRODUKSI", "TMP", "H H H H H H H H H OFF H H H H H"),
    ("OBI-98080925", "CHECKER 03", "CHECKER", "PTM", "H H H H H OFF H H H H S S H H H"),
]
PLACEHOLDER_ROWS = 2  # leftover formula rows: ID 0, name 0, every day a cek
SIGNERS = [("ADMIN DUMMY", "Adm Produksi"), ("MANAGER DUMMY", "Man. Produksi"),
           ("HRD DUMMY", "Man. HRD"), ("PJO DUMMY", "PJO PTM")]


def cek(column: int) -> str:
    return CEK_BY_COLUMN.get(col(column), "CEK")


def write_dates(ws) -> None:
    """Row 4 month labels, row 5 dates (first one typed, the rest =previous+1)."""
    ws["F4"] = "NOVEMBER"
    ws["K4"] = "DESEMBER"
    ws.merge_cells("F4:J4")
    ws.merge_cells("K4:AJ4")
    ws.cell(row=5, column=FIRST_DATE_COL, value=PERIOD_START)
    for c in range(FIRST_DATE_COL + 1, LAST_DATE_COL + 1):
        ws.cell(row=5, column=c, value=f"={col(c - 1)}5+1")
    for c in range(FIRST_DATE_COL, LAST_DATE_COL + 1):
        ws.cell(row=5, column=c).number_format = "d"
    for c in range(2, 5):
        ws.cell(row=1, column=c, value=c - 1)  # stray column numbers in row 1, as in the real file
    for c in range(FIRST_DATE_COL, 33):
        ws.cell(row=1, column=c, value=c - 2)


def write_codes(ws, r: int, codes: str) -> None:
    for d, value in enumerate(codes.split()):
        c = FIRST_DATE_COL + d
        ws.cell(row=r, column=c, value=cek(c) if value == "X" else value)


def write_signatures(ws, first_row: int, start_col: int) -> None:
    """'Dibuat/Diketahui/Disetujui' block. OPTDRV DRIVER puts it in column A."""
    labels = [(start_col, "Dibuat Oleh,"), (start_col + 4, "Diketahui,"), (31, "Disetujui,")]
    for c, text in labels:
        ws.cell(row=first_row, column=c, value=text)
    for i, (name, role) in enumerate(SIGNERS):
        c = start_col + i * 6 if i else start_col
        ws.cell(row=first_row + 6, column=c, value=name)
        ws.cell(row=first_row + 7, column=c, value=role)


def build_optdrv_sheet(wb, title, label, no_header, code_header, cuti_label, employees,
                       footer_col, freeze):
    ws = wb.create_sheet(title)
    ws["A2"] = f"REKAPAN JAM LEMBUR {label}"
    ws.merge_cells("A2:D2")
    ws["F2"] = "KETERANGAN : CEK = HADIR TETAPI TIDAK MEMASUKAN TIMESHEET"
    ws["A3"] = "PERIODE 26 NOVEMBER S/D 25 DESEMBER 2026"
    for c in range(FIRST_DATE_COL, 34):  # row 3: another formula row in the real file
        ws.cell(row=3, column=c, value="H" if c in (12, 30) else "Cek")
    for c, text in zip(range(1, 6), [no_header, "NAMA", "JABATAN", "ID", code_header]):
        ws.cell(row=4, column=c, value=text)
        ws.merge_cells(start_row=4, start_column=c, end_row=5, end_column=c)
    write_dates(ws)
    for i, text in enumerate(["H", "S", "I", "A", cuti_label, "OFF"]):
        ws.cell(row=5, column=37 + i, value=text)
    ws["AQ5"] = 0
    ws["AR4"] = "TOTAL TIDAK HADIR"
    ws["AS4"] = "Total"
    ws.merge_cells("AR4:AR5")
    ws.merge_cells("AS4:AS5")

    rows = [(n, p, i, code, codes) for n, p, i, code, codes in employees]
    rows += [(0, 0, 0, 0, " ".join(["X"] * 15))] * PLACEHOLDER_ROWS
    for k, (name, position, emp_id, code, codes) in enumerate(rows):
        r = DATA_START_ROW + k
        ws.cell(row=r, column=1, value=k + 1)
        ws.cell(row=r, column=2, value=name)
        ws.cell(row=r, column=3, value=time(0, 0) if position == 0 else position)
        ws.cell(row=r, column=3).number_format = "h:mm;@"
        ws.cell(row=r, column=4, value=emp_id)
        ws.cell(row=r, column=5, value=code)
        write_codes(ws, r, codes)
        rng = f"F{r}:AJ{r}"
        for i, crit in enumerate(["H", "S", "i", "A", "CUTI", "OFF"]):
            ws.cell(row=r, column=37 + i, value=f'=COUNTIF({rng},"{crit}")')
        ws.cell(row=r, column=43, value=f'=COUNTIF(G{r}:AJ{r},"0")')
        ws.cell(row=r, column=44, value=f"=SUM(AL{r}:AQ{r})")
        ws.cell(row=r, column=45, value=f"=AK{r}-AR{r}")
        ws.cell(row=r, column=46, value=k + 1)
    last = DATA_START_ROW + len(rows) - 1

    write_signatures(ws, last + 2, footer_col)
    ws.freeze_panes = freeze
    ws.auto_filter.ref = f"A5:AT{last}"
    ws.column_dimensions["B"].width = 30
    ws.column_dimensions["D"].width = 16


def build_supervisor_sheet(wb):
    ws = wb.create_sheet("ABSEN PENGAWAS & CHEKER")
    ws["A2"] = "REKAPAN ABSEN PENGAWAS & CHEKER"
    ws.merge_cells("A2:D2")
    ws["A3"] = "PERIODE  26 NOVEMBER  S/D 25 DESEMBER 2026"
    for c, text in zip(range(1, 6), ["NO.", "ID", "NAMA", "JABATAN", "TMP/PTM"]):
        ws.cell(row=4, column=c, value=text)
        ws.merge_cells(start_row=4, start_column=c, end_row=5, end_column=c)
    write_dates(ws)
    for i, text in enumerate(["H", "S", "I", "A", "CUTI", "OFF"]):
        ws.cell(row=5, column=37 + i, value=text)
    ws.merge_cells("AK4:AP4")
    ws["AQ4"] = "TOTAL TIDAK HADIR"
    ws["AR4"] = "Total"
    ws.merge_cells("AQ4:AQ5")
    ws.merge_cells("AR4:AR5")

    for k, (emp_id, name, position, code, codes) in enumerate(SUPERVISORS):
        r = DATA_START_ROW + k
        for c, value in enumerate([k + 1, emp_id, name, position, code], start=1):
            ws.cell(row=r, column=c, value=value)
        write_codes(ws, r, codes)
        # The real H total counts HM only up to AH; kept as is.
        ws.cell(row=r, column=37, value=f'=COUNTIF(F{r}:AJ{r},"H")+COUNTIF(F{r}:AH{r},"HM")')
        for i, crit in enumerate(["S", "I", "A", "HC", "OFF"]):
            ws.cell(row=r, column=38 + i, value=f'=COUNTIF(F{r}:AJ{r},"{crit}")')
        ws.cell(row=r, column=43, value=f"=SUM(AL{r}:AP{r})")
        ws.cell(row=r, column=44, value=f"=AK{r}-AQ{r}")
        ws.cell(row=r, column=45, value=k + 1)
    last = DATA_START_ROW + len(SUPERVISORS) - 1

    legend = [("H", "Hadir Shift 1 (Siang)"), ("HM", "Hadir Shift 2 (Malam)"), ("HC", "Cuti"),
              ("A", "Alpa"), ("I", "Izin"), ("S", "Sakit"), ("OFF", "Off"), ("DLK", "Dinas Luar Kota")]
    ws.cell(row=last + 2, column=2, value="Keterngan:")
    for i, (code, text) in enumerate(legend):
        ws.cell(row=last + 3 + i, column=2, value=code)
        ws.cell(row=last + 3 + i, column=3, value=text)
    write_signatures(ws, last + 3 + len(legend) + 2, 2)
    ws.freeze_panes = "M6"
    ws.auto_filter.ref = f"A5:AS{last}"
    ws.column_dimensions["C"].width = 30


def build(path: Path) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    build_optdrv_sheet(wb, "DRIVER RENTAL DAN PRO", "DRIVER", "NO.", "PM/PTM", "CUTI",
                       DRIVERS, footer_col=1, freeze="R6")
    build_optdrv_sheet(wb, "OPERATOR RENTAL DAN PRO", "OPERATOR", "NO", "PT", "HC",
                       OPERATORS, footer_col=2, freeze="O6")
    build_supervisor_sheet(wb)
    wb.save(path)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / OUTPUT.name
        build(raw)
        recalculate(raw, OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
