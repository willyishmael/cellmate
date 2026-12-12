"""Build the dummy HRIS attendance export used by the tests.

It copies the layout of the real HRIS "Kehadiran" export, with PTM and TMP
combined into one sheet the way HR combines them by hand. The MSC employees
and their statuses come from build_msc_attendance.py, so the two files stay
in sync. A few differences are planted on purpose (see DIFFERENCES).

    python tests/fixtures/build_hris_attendance.py
"""

from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook

from build_msc_attendance import EMPLOYEES, IGNORED_ID, PERIOD_START

OUTPUT = Path(__file__).parent / "hris_attendance.xlsx"

DAYS = 31  # HRIS always exports one day past the period (26/11 to 26/12)
LAST_UPLOADED = datetime(2026, 12, 9)  # export taken on 10 Dec, so 10 Dec is still empty

STATUS = {
    "H": "Hadir (H)", "HM": "Hadir shift malam (HM)", "A": "Alpa (A)", "S": "Sakit (S)",
    "I": "Izin (I)", "HC": "Cuti (C)", "DLK": "Dinas Luar Kota (DLK)", "OFF": "OFF",
}

STAFF = {"MANAGER MSC", "SPV MSC", "FOREMAN MSC", "FOREMAN PLUMBING", "FOREMAN MEKANIK ELEKTRIK"}

# Planted differences: (employee ID, "DD/MM", HRIS value; None = left blank)
DIFFERENCES = [
    ("OBI-90080825", "27/11", "Sakit (S)"),   # PTM: H in the report, S in HRIS
    ("OBI-91150326", "05/12", "Alpa (A)"),    # TMP: OFF in the report, A in HRIS
    ("OBI-90040326", "02/12", "Hadir (H)"),   # TMP: S in the report, H in HRIS
    ("OBI-91120325", "01/12", None),          # PTM: filled in the report, not uploaded
    ("OBI-90030626", "11/12", "Cuti (C)"),    # PTM: HRIS only, blank in the report
]
MISSING_FROM_HRIS = {IGNORED_ID, "OBI-91141125"}  # the manager (as in real data), one TMP employee

# Employees from other departments: the compare must ignore them.
OTHERS = [
    ("OBI-95010125", "KARYAWAN LAIN 01", "Site Obi", "Operator", "H"),
    ("OBI-95020325", "KARYAWAN LAIN 02", "Site Obi", "Driver", "HM"),
    ("OBI-95030626", "KARYAWAN LAIN 03", "Site Obi", "Staff", "H"),
    ("OBI-95040826", "KARYAWAN LAIN 04", "Site Obi", "Non Staff", "OFF"),
    ("OBI-9505126", "KARYAWAN LAIN 05", "Site Obi", None, "H"),
    ("TMPWNI-9000001", "KARYAWAN LAIN 06", "Site Wawoni", "Staff", "H"),
]


def day_key(day: datetime) -> str:
    return day.strftime("%d/%m")


def msc_rows(company: str) -> list[list]:
    rows = []
    for emp_id, name, position, code, codes, extra in EMPLOYEES:
        if code != company or emp_id in MISSING_FROM_HRIS:
            continue
        values = {}
        for d, value in enumerate(codes.split()):
            day = PERIOD_START + timedelta(days=d)
            if day <= LAST_UPLOADED:
                values[day_key(day)] = STATUS[value]
        for key_id, key, value in DIFFERENCES:
            if key_id == emp_id:
                values[key] = value
        dept = "Staff" if position in STAFF else "Non Staff"
        rows.append([emp_id, name, "Site Obi", dept, values])
    return rows


def other_rows() -> list[list]:
    rows = []
    for emp_id, name, branch, dept, code in OTHERS:
        values = {}
        day = PERIOD_START
        while day <= LAST_UPLOADED:
            values[day_key(day)] = STATUS[code]
            day += timedelta(days=1)
        rows.append([emp_id, name, branch, dept, values])
    return rows


def build(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Kehadiran"
    keys = [day_key(PERIOD_START + timedelta(days=i)) for i in range(DAYS)]
    ws.append(["Employee ID", "Nama Karyawan", "Cabang", "Departemen", *keys])

    # PTM export first, then the TMP export pasted below it.
    ptm = msc_rows("PTM")
    others = other_rows()
    for row in ptm[:6] + others[:3] + ptm[6:] + msc_rows("TMP") + others[3:]:
        emp_id, name, branch, dept, values = row
        ws.append([emp_id, name, branch, dept, *[values.get(k) for k in keys]])

    ws.column_dimensions["A"].width = 13
    wb.save(path)


def main() -> None:
    build(OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
