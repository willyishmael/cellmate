"""Checks on one row of the overtime report: its date, its columns, its hours, its total and its shift.

The report is typed by hand, so each check only reports; nothing is changed.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from model.data_class.settings import OvertimeSettings
from model.helper.date_utils import format_date, try_parse_date

TOLERANCE = 0.01  # hours

# Each shift's status and working hours. Extract and Compare use them for Status, Time In and
# Time Out; the overtime check warns when overtime falls inside them.
SHIFTS = {
    "SIANG": ("Hadir (H)", "07:00", "18:00"),
    "PAGI": ("Hadir (H)", "07:00", "18:00"),
    "MALAM": ("Hadir shift malam (HM)", "19:00", "06:00"),
}

# Each shift's break: overtime in it is valid, so the overtime check leaves it out.
# PAGI is sometimes written for SIANG, so it is treated as SIANG.
BREAKS = {
    "SIANG": ("12:00", "13:00"),
    "PAGI": ("12:00", "13:00"),
    "MALAM": ("00:00", "01:00"),
}


def shift_key(shift) -> str:
    """A shift cell as a key of SHIFTS: "Siang " -> "SIANG"."""
    return str(shift).strip().upper()


def shift_overlap(
    begin: float, end: float, shift_start: float, shift_end: float, rest: tuple[float, float] | None = None,
) -> list[tuple[float, float]]:
    """The parts of overtime begin-end that fall inside a shift, as (from, to) clock hours, in time order.

    rest: the shift's break, which doesn't count. All of them may run past midnight (the end
    earlier than the start). Touching the shift's or the break's edge isn't an overlap.
    """
    spans = [(shift_start, shift_end)] if rest is None else [(shift_start, rest[0]), (rest[1], shift_end)]
    ot_end = end if end > begin else end + 24
    found = []
    for span_start, span_end in spans:
        length = (span_end - span_start) % 24
        for start in (span_start - 24, span_start, span_start + 24):
            lo, hi = max(begin, start), min(ot_end, start + length)
            if hi - lo > TOLERANCE:
                found.append((lo, hi))
    return [(lo % 24, hi % 24) for lo, hi in sorted(found)]

# "4", "4(X2)", "3,5 (x2)", "3.5(X1)"
_HOURS = re.compile(r"^(\d+(?:[.,]\d+)?)\s*(?:\(\s*[xX]\s*(\d+(?:[.,]\d+)?)\s*\))?$")
_CLOCK = re.compile(r"^(\d{1,2})[:.](\d{2})(?::\d{2})?$")


def payroll_period(date_start_str: str, date_end_str: str) -> tuple[date, date]:
    """The payroll period (26th to 25th) holding the selected dates; two or more if they span a boundary."""
    start = try_parse_date(date_start_str)
    end = try_parse_date(date_end_str) or start
    if start.day >= 26:
        first = start.replace(day=26)
    else:
        first = (start.replace(day=1) - timedelta(days=1)).replace(day=26)
    if end.day <= 25:
        last = end.replace(day=25)
    else:
        last = (end.replace(day=28) + timedelta(days=4)).replace(day=25)
    return first, last


def parse_hours(value) -> tuple[float, float] | None:
    """Column J as (hours, multiplier): "4(X2)" -> (4, 2); "4" or 4 -> (4, 1). None if it can't be read."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value), 1.0
    match = _HOURS.match(str(value).strip())
    if not match:
        return None
    hours = float(match.group(1).replace(",", "."))
    multiplier = float(match.group(2).replace(",", ".")) if match.group(2) else 1.0
    return hours, multiplier


def parse_clock(value) -> float | None:
    """A start or finish time as hours after midnight (18:30 -> 18.5). None if it can't be read."""
    if isinstance(value, datetime):
        value = value.time()
    if isinstance(value, time):
        return value.hour + value.minute / 60 + value.second / 3600
    if isinstance(value, timedelta):
        return value.total_seconds() / 3600 % 24
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < 1:
        return value * 24  # Excel stores a time as a fraction of a day
    match = _CLOCK.match(str(value).strip())
    if match and int(match.group(1)) < 24 and int(match.group(2)) < 60:
        return int(match.group(1)) + int(match.group(2)) / 60
    return None


def _empty(value) -> bool:
    return value is None or str(value).strip() == ""


def _number(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip().replace(",", "."))
    except ValueError:
        return None


def _clock_text(hours: float) -> str:
    minutes = round(hours * 60)
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


def _show(value) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


# The columns a filled-in row needs, in report order: (name, settings attribute).
ROW_FIELDS = (
    ("date", "date_col"), ("shift", "shift_col"), ("start", "ovt_start_col"),
    ("finish", "ovt_end_col"), ("hours", "ovt_hour_col"), ("total", "ovt_col"),
)
# Extract and Compare leave a row out when one of these is empty.
NEEDED_TO_READ = {"date", "shift", "hours", "total"}


def _and_list(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def check_overtime_row(
    ws: Worksheet,
    row: int,
    settings: OvertimeSettings,
    employee: str,
    date_start_str: str,
    period: tuple[date, date],
) -> list[tuple[str, dict]]:
    """Problems with a filled-in overtime row, as (message for the log, its parts for the Log
    panel: sheet, rows, id, name, date, text). Blank rows give none.

    employee is "ID NAME" ("" when the block has no ID).

    A row is blank when its date, shift and start are empty and its hours and total are empty
    or zero: reports come prefilled with "0(X2)" and formulas. The finish doesn't count, as
    some blank rows have a typed one.
    """
    cell = lambda col: ws.cell(row=row, column=col).value
    raw_date = cell(settings.date_col)
    shift = cell(settings.shift_col)
    start = cell(settings.ovt_start_col)
    finish = cell(settings.ovt_end_col)
    hours_text = cell(settings.ovt_hour_col)
    total = cell(settings.ovt_col)
    parsed = None if _empty(hours_text) else parse_hours(hours_text)  # (hours, multiplier)
    zero_hours = parsed is not None and parsed[0] == 0
    no_hours = _empty(hours_text) or zero_hours
    no_total = _empty(total) or _number(total) == 0
    if all(_empty(v) for v in (raw_date, shift, start)) and no_hours and no_total:
        return []

    where = f'Overtime report (sheet "{ws.title}"), row {row}, {employee or "no ID"}'
    emp_id, _, emp_name = employee.partition(" ")
    shown_date = ""
    problems = []
    letter = get_column_letter

    def add(text: str) -> None:
        problems.append((f"{where}: {text}", {
            "sheet": ws.title, "rows": f"Row {row}", "id": emp_id or "no ID", "name": emp_name,
            "date": shown_date, "text": text,
        }))

    # 1. The date, inside the payroll period
    row_date = None
    if not _empty(raw_date):
        try:
            row_date = try_parse_date(format_date(raw_date, date_start_str))
        except Exception:
            row_date = None
        if row_date is None:
            add(f'the date "{_show(raw_date)}" in column {letter(settings.date_col)} can\'t be read')
        elif not (period[0] <= row_date <= period[1]):
            add(
                f"date {row_date.isoformat()} is outside the payroll period "
                f"{period[0].isoformat()} to {period[1].isoformat()}, so it was skipped"
            )
    if row_date is not None:
        where = f"{where}, {row_date.isoformat()}"
        shown_date = row_date.isoformat()

    # 2. Every column filled in, and hours above 0 (0 is the prefilled "0(X2)", so they were
    #    forgotten); say when Extract and Compare leave the row out
    missing = [name for name, attr in ROW_FIELDS if _empty(cell(getattr(settings, attr)))]
    faults = []
    if missing:
        named = [f"{name} ({letter(getattr(settings, attr))})" for name, attr in ROW_FIELDS if name in missing]
        faults.append(f"{_and_list(named)} {'is' if len(named) == 1 else 'are'} empty")
    if zero_hours:
        faults.append(f"hours ({letter(settings.ovt_hour_col)}) is 0")
    if faults:
        # "0(X2)" with a total typed over the formula is still read
        left_out = NEEDED_TO_READ & set(missing) or (zero_hours and (no_total or hours_text == 0))
        skipped = ", so the row was skipped" if left_out else ""
        add(" and ".join(faults) + skipped)

    # Column J: hours and multiplier
    if not _empty(hours_text) and parsed is None:
        add(f'"{_show(hours_text)}" in column {letter(settings.ovt_hour_col)} can\'t be read as hours')

    # 3. Hours = finish - start (past midnight when the finish is earlier), if the template checks it
    if parsed and not _empty(start) and not _empty(finish):
        begin, end = parse_clock(start), parse_clock(finish)
        if begin is None or end is None:
            bad, col = (start, settings.ovt_start_col) if begin is None else (finish, settings.ovt_end_col)
            add(f'the time "{_show(bad)}" in column {letter(col)} can\'t be read')
        elif settings.check_hours_against_start_and_finish:
            worked = end - begin if end >= begin else end + 24 - begin
            if abs(worked - parsed[0]) > TOLERANCE:
                add(
                    f"{_clock_text(begin)} to {_clock_text(end)} is {_show(round(worked, 2))} hours, "
                    f"but column {letter(settings.ovt_hour_col)} says {_show(hours_text)}"
                )

    # 4. Total = hours x multiplier
    if parsed and not _empty(total):
        value = _number(total)
        expected = parsed[0] * parsed[1]
        if value is None:
            add(f'the total "{_show(total)}" in column {letter(settings.ovt_col)} can\'t be read')
        elif abs(value - expected) > TOLERANCE:
            add(
                f"total in column {letter(settings.ovt_col)} is {_show(value)}, "
                f"but {_show(hours_text)} makes {_show(round(expected, 2))}"
            )

    # 5. The shift is one Cellmate knows, and (if the template checks it) the overtime is
    #    outside its working hours (its break isn't working hours)
    if not _empty(shift):
        key = shift_key(shift)
        if key not in SHIFTS:
            add(
                f'shift "{_show(shift)}" isn\'t one Cellmate knows ({", ".join(SHIFTS)}), '
                "so its hours weren't checked and Time In and Time Out are empty"
            )
        elif settings.check_overtime_against_shift_hours:
            begin, end = parse_clock(start), parse_clock(finish)  # empty or unreadable: warned above
            _, shift_from, shift_to = SHIFTS[key]
            rest = BREAKS.get(key)
            if begin is not None and end is not None and begin != end:
                rest_hours = (parse_clock(rest[0]), parse_clock(rest[1])) if rest else None
                if shift_overlap(begin, end, parse_clock(shift_from), parse_clock(shift_to), rest_hours):
                    add(f"overtime {_clock_text(begin)} to {_clock_text(end)} overlaps the {key} shift")
    return problems
