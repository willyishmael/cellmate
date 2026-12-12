"""Build the dummy MSC attendance workbook used by the tests.

It copies the layout of the real MSC department file (template "MSC kws"),
with fake names, IDs and codes. Run it again after a layout change:

    python tests/fixtures/build_msc_attendance.py

LibreOffice must be installed. The app reads cached formula values
(data_only=True), and openpyxl can't write them, so the file is
recalculated with LibreOffice after it is built.
"""

import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

OUTPUT = Path(__file__).parent / "attendance_msc.xlsx"

PERIOD_START = datetime(2026, 11, 26)
DAYS = 31  # F..AJ. AJ (the 31st day) is hidden because this period has 30 days.
FIRST_DATE_COL = 6  # F
TOTAL_COL = FIRST_DATE_COL + DAYS  # AK

IGNORED_ID = "OBI-90010124"  # row 5, the manager. Tests put it in ignore_list.

# (id, name, position, company code, codes from 26 Nov, extra future codes by column)
# Codes are filled up to 10 Dec (15 days), like a month still in progress.
EMPLOYEES = [
    (IGNORED_ID, "KARYAWAN 01", "MANAGER MSC", "PTM", "H H H H H H H H H H OFF H H H H", {}),
    ("OBI-90021223", "KARYAWAN 02", "SPV MSC", "PTM", "H H H H H H H H H H OFF H H H H", {}),
    ("OBI-90030626", "KARYAWAN 03", "FOREMAN MSC", "PTM", "H H H OFF H H H H H H H H H H H", {"X": "HC"}),
    ("OBI-90040326", "KARYAWAN 04", "FOREMAN PLUMBING", "TMP", "H H H OFF H H S S H H H H H H H", {}),
    ("OBI-90050325", "KARYAWAN 05", "FOREMAN MEKANIK ELEKTRIK", "TMP", "H H OFF H H H H H H H H DLK DLK DLK H", {}),
    ("OBI-9060423", "KARYAWAN 06", "ELEKTRIK", "PTM", "HC HC HC HC HC HC HC HC HC HC HC HC HC HC HC", {}),
    ("OBI-90070526", "KARYAWAN 07", "ELEKTRIK", "PTM", "HC H H H H H H H H H H H H H HM", {}),
    ("OBI-90080825", "KARYAWAN 08", "ELEKTRIK", "PTM", "H H H HM HM HM HM HM HM HM HM H H H H", {}),
    ("OBI-90090626", "KARYAWAN 09", "HELPER ELEKTRIK", "PTM", "HM HM HM HM H H H H H H HM HM HM HM HM", {"U": "HC"}),
    ("OBI-9100223", "KARYAWAN 10", "CREW KONSTRUKSI", "PTM", "HM HM HM OFF H H H H H I H HM HM HM HM", {}),
    ("OBI-91110125", "KARYAWAN 11", "CREW KONSTRUKSI", "TMP", "H H H H H A H H H H H H H OFF H", {"U": "HC"}),
    ("OBI-91120325", "KARYAWAN 12", "HELPER KONSTRUKSI", "PTM", "H H OFF H H H H H H H H H S H H", {}),
    ("OBI-91130625", "KARYAWAN 13", "HELPER KONSTRUKSI", "PTM", "H H H H HM HM HM HM HM HM OFF H H H H", {}),
    ("OBI-91141125", "KARYAWAN 14", "HELPER KONSTRUKSI", "TMP", "HC HC HC HC HC HC HC HC HC HC HC HC HC HC HC", {}),
    ("OBI-91150326", "KARYAWAN 15", "HELPER KONSTRUKSI", "TMP", "H H H H H H H H H OFF H H I H H", {}),
    ("OBI-91160125", "KARYAWAN 16", "WELDER", "PTM", "H DLK DLK H H H H H H H H H H OFF H", {}),
    ("OBI-91170625", "KARYAWAN 17", "TUKANG BANGUNAN", "PTM", "H H H H H H H H H H OFF H H A H", {"X": "HC"}),
    ("OBI-91180126", "KARYAWAN 18", "TUKANG BANGUNAN", "TMP", "H H H OFF H H H H HC HC HC HC HC HC HC", {}),
]

DATA_START_ROW = 5
TOTALS = [  # header in row 4, COUNTIF formula over the 30 visible days
    ("Hari Kerja", 'COUNTIF({r},"H")+COUNTIF({r},"HM")'),
    ("S", 'COUNTIF({r},"S")'),
    ("I", 'COUNTIF({r},"I")'),
    ("A", 'COUNTIF({r},"A")'),
    ("HM", 'COUNTIF({r},"HM")'),
    ("H", 'COUNTIF({r},"H")'),
    ("OFF", 'COUNTIF({r},"OFF")'),
    ("CT", 'COUNTIF({r},"HC")'),
    ("D", 'COUNTIF({r},"DLK")'),
]
LEGEND = [("H", "SIANG"), ("HM", "MALAM"), ("S", "SAKIT"), ("A", "ALPA"),
          ("I", "IJIN"), ("HC", "CUTI"), ("OFF", "OFFDAY"), ("DLK", "DINAS")]
MERGES = [
    "A1:C2", "D2:H2", "A3:A4", "B3:B4", "C3:C4", "D3:D4", "E3:E4", "AK3:AS3",
    "D24:E24", "F24:Y24", "Z24:AS24",
    "D31:E31", "F31:O31", "P31:Y31", "Z31:AG31", "AK31:AS31",
    "D32:E32", "F32:O32", "P32:Y32", "Z32:AG32", "AK32:AS32",
    "B34:D34", "J34:L34", "Q34:S34",
]


def col(n: int) -> str:
    return get_column_letter(n)


def build(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "MSC"

    ws["D1"] = "REKAPAN ABSEN DIVISI MSC"
    ws["D2"] = "Periode 26 November - 25 Desember 2026"

    # Header rows: row 3 shows day names (=F4), row 4 holds the real dates.
    for label, c in zip(["NO.", "ID", "NAMA", "JABATAN", "KODE MP"], "ABCDE"):
        ws[f"{c}3"] = label
    for i in range(DAYS):
        c = col(FIRST_DATE_COL + i)
        ws[f"{c}4"] = PERIOD_START + timedelta(days=i)
        ws[f"{c}4"].number_format = "[$-409]d/mmm;@"
        ws[f"{c}3"] = f"={c}4"
        ws[f"{c}3"].number_format = "[$-21]ddd"
    ws[f"{col(TOTAL_COL)}3"] = "TOTAL"
    for i, (label, _) in enumerate(TOTALS):
        ws.cell(row=4, column=TOTAL_COL + i, value=label)

    # Data rows, plus one blank row (23) that still has the TOTAL formulas.
    last_visible = col(TOTAL_COL - 2)  # AI
    for i, (emp_id, name, position, code, codes, extra) in enumerate(EMPLOYEES):
        r = DATA_START_ROW + i
        ws[f"A{r}"] = 1 if i == 0 else f"=A{r - 1}+1"
        ws[f"B{r}"] = emp_id
        ws[f"C{r}"] = name
        ws[f"D{r}"] = position
        ws[f"E{r}"] = code
        ws[f"E{r}"].number_format = "h:mm;@"
        for d, value in enumerate(codes.split()):
            ws.cell(row=r, column=FIRST_DATE_COL + d, value=value)
        for c, value in extra.items():
            ws[f"{c}{r}"] = value
    for r in range(DATA_START_ROW, DATA_START_ROW + len(EMPLOYEES) + 1):
        rng = f"F{r}:{last_visible}{r}"
        for i, (_, formula) in enumerate(TOTALS):
            ws.cell(row=r, column=TOTAL_COL + i, value="=" + formula.format(r=rng))

    # Footer: code legend in column B, signature block.
    ws["B24"] = "KETERANGAN :"
    ws["D24"] = "Dibuat Oleh,"
    ws["F24"] = "Diketahui Oleh,"
    ws["Z24"] = "Disetujui Oleh,"
    for i, (code, label) in enumerate(LEGEND):
        ws[f"B{25 + i}"] = code
        ws[f"C{25 + i}"] = label
    signers = [("D", "ADMIN DUMMY", "Adm.Umum"), ("F", "KARYAWAN 01", "Manager.MSC"),
               ("P", "HRD DUMMY", "Manager. HRD"), ("Z", "DEPUTY DUMMY", "Deputy Site Manager"),
               ("AK", "SITE DUMMY", "Site Manager")]
    for c, name, role in signers:
        ws[f"{c}31"] = name
        ws[f"{c}32"] = role
    for c in list(range(4, 34)) + list(range(TOTAL_COL, TOTAL_COL + len(TOTALS))):
        ws.cell(row=33, column=c, value=".")

    for rng in MERGES:
        ws.merge_cells(rng)
    for c, width in {"A": 7.5, "B": 19, "C": 34, "D": 21.5, "E": 7.5}.items():
        ws.column_dimensions[c].width = width
    ws.column_dimensions[col(TOTAL_COL - 1)].hidden = True  # AJ
    ws.freeze_panes = "F5"
    wb.save(path)


def find_soffice() -> str:
    for name in ("soffice", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    mac = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    if mac.exists():
        return str(mac)
    sys.exit("LibreOffice (soffice) not found. Install it to build the fixture.")


def recalculate(src: Path, dest: Path) -> None:
    """Open and re-save with LibreOffice so formula values are cached."""
    with tempfile.TemporaryDirectory() as out_dir:
        subprocess.run(
            [find_soffice(), "--headless", "--calc", "--convert-to", "xlsx",
             "--outdir", out_dir, str(src)],
            check=True, capture_output=True,
        )
        shutil.move(Path(out_dir) / src.name, dest)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / OUTPUT.name
        build(raw)
        recalculate(raw, OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
