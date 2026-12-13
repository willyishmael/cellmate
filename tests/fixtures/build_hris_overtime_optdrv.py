"""Build the dummy HRIS overtime export that matches overtime_optdrv.xlsx.

Same layout as hris_overtime.xlsx (see build_hris_overtime.py): header in
row 1 after William deletes the title rows, dates as text "DD-Mon-YYYY"
from column H, total hours per day, 0 = none.

    python tests/fixtures/build_hris_overtime_optdrv.py

Most values match overtime_optdrv.xlsx. DIFFERENCES lists the planted ones.
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).parent))
from build_optdrv_overtime import FILLED_DAYS, NORMAL, PERIOD_START, SHEETS  # noqa: E402

OUTPUT = Path(__file__).parent / "hris_overtime_optdrv.xlsx"
DAYS = 30  # 26 Nov - 25 Dec

# (id, "DD/MM") -> HRIS value, replacing the manual one.
DIFFERENCES = {
    ("OBI-93010125", "01/12"): 7.5,  # manual 17.5
    ("OBI-93030925", "28/11"): 0,    # manual 7.5
    ("OBI-94040126", "03/12"): 7.5,  # manual 0
    ("OBI-93040126", "05/12"): 7.5,  # manual cell blank
}
MISSING_FROM_HRIS = {"OBI-94050824"}

OTHERS = [
    ("OBI-90030626", "KARYAWAN 03", "FOREMAN MSC", "PTM", {"07/12": 4}),
    ("OBI-95020325", "KARYAWAN LAIN 02", "MEKANIK", "TMP", {"03/12": 8}),
]


def manual_values(changes: dict) -> dict[str, float]:
    values = dict(enumerate(NORMAL))
    values.update(changes)
    days = {}
    for day, v in values.items():
        if day < DAYS and v:
            days[(PERIOD_START + timedelta(days=day)).strftime("%d/%m")] = v
    return days


def build(path: Path) -> None:
    rows = []
    for sheet, (_, employees) in SHEETS.items():
        for emp_id, name, position, code, changes in employees:
            if emp_id in MISSING_FROM_HRIS:
                continue
            days = manual_values(changes)
            for (who, ddmm), value in DIFFERENCES.items():
                if who == emp_id:
                    days[ddmm] = value
            dept = "RENTAL & PRODUKSI"
            rows.append((emp_id, name, position, code, dept, days))
    rows += [(i, n, p, c, "MSC" if "LAIN" not in n else "PLANT", d) for i, n, p, c, d in OTHERS]

    wb = Workbook()
    ws = wb.active
    ws.title = "Rekap Lembur"
    dates = [PERIOD_START + timedelta(days=i) for i in range(DAYS)]
    head = ["No", "NAMA", "ID", "JABATAN", "SITE", "DEPARTEMEN", "HARI LEMBUR"]
    ws.append(head + [d.strftime("%d-%b-%Y") for d in dates] + ["TOTAL JAM LEMBUR"])
    for i, (emp_id, name, position, code, dept, days) in enumerate(rows, start=1):
        values = [days.get(d.strftime("%d/%m"), 0) for d in dates]
        ws.append([i, name, emp_id, position, "Site Obi", dept, sum(1 for v in values if v)]
                  + values + [sum(values)])
    wb.save(path)


def main() -> None:
    build(OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
