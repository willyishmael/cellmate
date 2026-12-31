"""Each employee's total in the overtime report against their total in the HRIS export (warn only).

The day-by-day compare sees only the selected dates. The totals cover every day the export
holds, and rows Compare skips, so they catch what it can't.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from model.data_class.settings import HrisSettings, OvertimeSettings
from model.helper.date_utils import format_date, try_parse_date
from model.helper.overtime_row_check import TOLERANCE, _empty, _number, _show


@dataclass
class BlockTotal:
    """One employee block of the report."""
    sheet: str
    row: int  # its first row
    employee_id: str
    name: str
    total: object  # column L as typed: the block's rows added up by a formula
    days: dict[date, float]  # column K added up per day


@dataclass
class HrisTotals:
    totals: dict[str, float] = field(default_factory=dict)  # employee ID -> total
    unreadable: dict[str, str] = field(default_factory=dict)  # employee ID -> the total as typed
    days: dict[str, set[date]] = field(default_factory=dict)  # employee ID -> the days its total covers
    all_days: set[date] = field(default_factory=set)
    days_with_overtime: set[date] = field(default_factory=set)
    no_total: bool = False  # a sheet's last column is a date


def total_col(settings: OvertimeSettings) -> int:
    """The block total's column (L), next to the row total (K)."""
    return settings.ovt_col + 1


def read_block_totals(
    ws: Worksheet, settings: OvertimeSettings, blocks: dict[int, tuple[str, str]], last_data_row: int,
    date_start_str: str,
) -> list[BlockTotal]:
    """The totals of a report sheet's blocks. blocks: {first row: (ID, name)}, from find_overtime_blocks."""
    found = []
    first_rows = sorted(blocks)
    for first, following in zip(first_rows, [*first_rows[1:], last_data_row + 1]):
        days: dict[date, float] = {}
        for row in range(first, following):
            day = try_parse_date(format_date(ws.cell(row=row, column=settings.date_col).value, date_start_str))
            hours = _number(ws.cell(row=row, column=settings.ovt_col).value)
            if day and hours:
                days[day] = days.get(day, 0) + hours
        found.append(BlockTotal(ws.title, first, *blocks[first], ws.cell(row=first, column=total_col(settings)).value, days))
    return found


def read_hris_totals(ws: Worksheet, hris: HrisSettings, date_start_str: str, found: HrisTotals) -> None:
    """Add an HRIS sheet's totals, from its last column, to found."""
    def text(row: int, col: int) -> str:
        value = ws.cell(row=row, column=col).value
        return "" if value is None else str(value).strip()

    def header_day(col: int) -> date | None:
        return try_parse_date(format_date(ws.cell(row=hris.date_header_row, column=col).value, date_start_str))

    last_col = next((c for c in range(ws.max_column, 0, -1) if text(hris.date_header_row, c)), 0)
    if last_col < hris.first_date_col or header_day(last_col):
        found.no_total = True
        return

    rows = [row for row in range(hris.data_start_row, ws.max_row + 1) if text(row, hris.employee_id_col)]
    covered = set()
    for col in range(hris.first_date_col, last_col):
        day = header_day(col)
        # The export has an extra date column with nothing in it: not a day it covers
        if day is None or not any(text(row, col) for row in rows):
            continue
        covered.add(day)
        if any(_number(ws.cell(row=row, column=col).value) for row in rows):
            found.days_with_overtime.add(day)
    found.all_days |= covered

    for row in rows:
        emp_id = text(row, hris.employee_id_col)
        value = ws.cell(row=row, column=last_col).value
        number = 0.0 if _empty(value) else _number(value)
        if number is None:
            found.unreadable[emp_id] = _show(value)
            continue
        found.totals[emp_id] = found.totals.get(emp_id, 0) + number
        found.days.setdefault(emp_id, set()).update(covered)


def why_not_checked(hris: HrisTotals, period: tuple[date, date]) -> str | None:
    """Why the totals can't be compared, or None when they can."""
    if hris.no_total:
        return "the export's last column is a date, not a total"
    if any(not period[0] <= day <= period[1] for day in hris.days_with_overtime):
        return f"the export has overtime outside the payroll period {period[0].isoformat()} to {period[1].isoformat()}"
    return None


def check_totals(
    blocks: list[BlockTotal], hris: HrisTotals, period: tuple[date, date], settings: OvertimeSettings,
) -> list[tuple[BlockTotal | str, str]]:
    """The employees whose totals differ, as (their first block, what's wrong), in report order.

    When the export covers the whole payroll period the report's total is column L; otherwise
    it is column K added up for the days the export covers. A sheet with no totals in column L
    at all gives one problem, with the sheet's title in place of the block.
    """
    letter, row_letter = get_column_letter(total_col(settings)), get_column_letter(settings.ovt_col)
    whole_period = {period[0] + timedelta(days=i) for i in range((period[1] - period[0]).days + 1)}
    employees: dict[str, list[BlockTotal]] = {}
    for block in blocks:
        employees.setdefault(block.employee_id, []).append(block)
    no_totals = {b.sheet for b in blocks} - {b.sheet for b in blocks if not _empty(b.total)}

    problems: list[tuple[BlockTotal | str, str]] = []
    reported_sheets = set()
    for emp_id, own in employees.items():
        first = own[0]
        added = f" ({len(own)} blocks added)" if len(own) > 1 else ""
        days = hris.days.get(emp_id, hris.all_days)
        if whole_period <= days:
            without = [b.sheet for b in own if b.sheet in no_totals]
            if without:
                for sheet in without:
                    if sheet not in reported_sheets:
                        reported_sheets.add(sheet)
                        problems.append((sheet, f"column {letter} has no totals, so they weren't compared with HRIS"))
                continue
            bad = next((b for b in own if _number(b.total) is None), None)
            if bad:
                what = f"total in column {letter} is empty" if _empty(bad.total) else \
                    f'the total "{_show(bad.total)}" in column {letter} can\'t be read'
                problems.append((bad, f"{what}, so it wasn't compared with the HRIS total"))
                continue
            manual = sum(_number(b.total) for b in own)
            said = f"total in column {letter} is {_show(round(manual, 2))}{added}"
        else:
            manual = sum(hours for b in own for day, hours in b.days.items() if day in days)
            span = f" from {min(days).isoformat()} to {max(days).isoformat()}" if days else ""
            said = f"column {row_letter} adds up to {_show(round(manual, 2))}{added}{span}"

        if emp_id in hris.unreadable:
            problems.append((first, f'the HRIS total "{hris.unreadable[emp_id]}" can\'t be read'))
        elif emp_id not in hris.totals:
            if abs(manual) > TOLERANCE:
                problems.append((first, f"{said}, but the employee isn't in the HRIS export"))
        elif abs(manual - hris.totals[emp_id]) > TOLERANCE:
            problems.append((first, f"{said}, but the HRIS total is {_show(round(hris.totals[emp_id], 2))}"))
    return problems
