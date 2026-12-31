import logging
from pathlib import Path
from typing import Optional

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from model.base_processor import ATTENDANCE_TWICE, BaseProcessor
from model.data_class.settings import AttendanceSettings, HrisSettings
from model.helper.date_utils import format_date
from model.helper.export_file_formatter import ExportFileFormatter
from model.helper.hris_templates import DEFAULT_HRIS_SETTINGS, HRIS_OVERTIME
from model.helper.save_utils import WorkbookSaveError, save_workbook_with_fallback
from model.helper.cancel import begin_saving, check_cancelled
from model.helper.log_parts import parts as log_parts
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime_optdrv.overtime_optdrv_comparator import OvertimeOptdrvComparator

logger = logging.getLogger(__name__)

ALL_CODES = ("PM", "PTM", "TMP")  # the whole department, whatever the templates upload

SHEET_OVERTIME = "Overtime not in reports"
NOTHING = "Nothing to report."


class DepartmentChecker(BaseProcessor):
    """Check a department's manual reports against the HRIS overtime export.

    The attendance report's employee IDs define the department. The check lists HRIS
    overtime for a department employee on a day with no entry in the overtime or
    OPTDRV Overtime report. IDs on the attendance template's ignore list are left out.

    Employees missing from HRIS aren't listed: the HRIS export has only the
    employees whose overtime was uploaded.
    """

    def __init__(self, formatter: Optional[ExportFileFormatter] = None):
        super().__init__()
        self.formatter = formatter or ExportFileFormatter()

    def check(
        self,
        attendance_settings: dict,
        overtime_settings: Optional[dict],
        optdrv_settings: Optional[dict],
        date_start_str: str,
        date_end_str: str,
        attendance_file: str,
        overtime_file: Optional[str],
        optdrv_file: Optional[str],
        hris_file: str,
        hris_settings: Optional[dict] = None,
        output_dir: Optional[str] = None,
    ) -> Path:
        """Run the check and save the result (next to the attendance report unless output_dir is given). Returns its path."""
        if not overtime_file and not optdrv_file:
            raise ValueError("Add the Overtime file, the OPTDRV Overtime file, or both.")
        logger.info("Starting department check...", extra=log_parts("start"))

        attendance = self.apply_attendance_settings(attendance_settings)
        hris = self.apply_hris_settings(hris_settings or DEFAULT_HRIS_SETTINGS[HRIS_OVERTIME], HRIS_OVERTIME)
        ignored = set(attendance.ignore_list)

        # Department employees: ID -> name, from the attendance report
        department = self._read_attendance(attendance_file, attendance, date_start_str, date_end_str)

        # Overtime entries in the manual reports: (date, ID)
        entries: set[tuple[str, str]] = set()
        if overtime_file:
            self._read_overtime(overtime_settings, overtime_file, date_start_str, date_end_str, entries)
        if optdrv_file:
            self._read_optdrv(optdrv_settings, optdrv_file, date_start_str, date_end_str, entries)

        hris_overtime = self._read_hris(hris_file, hris, date_start_str, date_end_str)

        overtime_rows = sorted(
            (emp_id, date, department[emp_id], hours)
            for (date, emp_id), hours in hris_overtime.items()
            if emp_id in department and emp_id not in ignored and (date, emp_id) not in entries
        )
        logger.info("Overtime not in reports: %s day(s).", len(overtime_rows),
                    extra=log_parts("result", label="Overtime not in reports", value=f"{len(overtime_rows)} day(s)"))

        wb = self._build_workbook(overtime_rows)
        return self._save(wb, attendance_file, attendance_settings.get("template_name"), date_start_str, date_end_str, output_dir)

    # --- reading ------------------------------------------------------------------------

    def _read_attendance(self, path: str, settings: AttendanceSettings, start: str, end: str) -> dict[str, str]:
        """Employee ID -> name for every row of the attendance report, ignored IDs included."""
        wb = self.load_source_wb(path)
        employees: dict[str, str] = {}
        seen_rows: list[tuple[str, int, str, str]] = []  # for check_repeated_rows
        for ws in self.get_source_sheets(wb, settings.sheet_names, "Attendance report"):
            logger.info("Reading attendance sheet: %s", ws.title, extra=log_parts("sheet", report="Attendance report", sheet=ws.title, company=""))
            last_data_row = self._last_data_row(ws, settings.data_start_row, settings.row_counter_col)

            # The period must be in the report, as for Extract and Compare
            first_date_col = settings.company_code_col + 1
            header_dates = []
            for col in range(first_date_col, ws.max_column + 1):
                try:
                    header_dates.append((col, format_date(ws.cell(row=settings.date_header_row, column=col).value, start)))
                except Exception:
                    continue
            self.warn_header_dates(ws, settings.date_header_row, first_date_col, start)
            start_col, end_col = self.find_period_columns(
                ws, "manual report", header_dates, settings.date_header_row, start, end
            )
            count, ignored = self.count_employees(
                ws, settings.data_start_row, last_data_row, settings.employee_id_col, settings.ignore_list
            )
            self.log_rows_read(
                ws, settings.data_start_row, last_data_row, count, ignored, (start_col, end_col)
            )
            self.check_repeated_rows(
                ws, settings.data_start_row, last_data_row, settings.employee_id_col, settings.employee_name_col,
                seen_rows, "Attendance report", ATTENDANCE_TWICE, settings.ignore_list
            )

            for row in range(settings.data_start_row, last_data_row + 1):
                check_cancelled()
                raw_id = ws.cell(row=row, column=settings.employee_id_col).value
                if not raw_id or not self._text(raw_id):  # skipped by the Attendance compare too (e.g. 0)
                    continue
                emp_id = self._text(raw_id)
                name = ws.cell(row=row, column=settings.employee_name_col).value
                if emp_id not in settings.ignore_list:
                    self.check_employee_name(ws, row, settings.employee_name_col, name)
                employees.setdefault(emp_id, self._text(name))
        return employees

    def _read_overtime(self, settings: dict, path: str, start: str, end: str, entries: set) -> None:
        """Add the overtime report's entries to `entries`.

        Read by the Overtime compare's own rules, so both agree on what an entry is.
        """
        reader = OvertimeComparator(self.formatter)
        parsed = reader.apply_overtime_settings(settings)
        wb = reader.load_source_wb(path)
        targets = {code: None for code in ALL_CODES}  # every company's sheet is read, ticked or not
        sheets = reader.get_source_sheets(wb, parsed.sheet_names, "Overtime report")
        # A ticked company with no sheet: its HRIS overtime would show as not in the reports
        reader.warn_ticked_companies_without_sheet(sheets, [code for code, ticked in parsed.company_codes.items() if ticked])
        for ws in sheets:
            reader._process_overtime_sheet(ws, parsed, targets, start, end)
        for record in reader.overtime_index.values():
            entries.add((record["date"], self._text(record["employee_id"])))

    def _read_optdrv(self, settings: dict, path: str, start: str, end: str, entries: set) -> None:
        """Add the OPTDRV Overtime report's entries to `entries`."""
        reader = OvertimeOptdrvComparator(self.formatter)
        parsed = reader.apply_overtime_optdrv_settings(settings)
        wb = reader.load_source_wb(path)
        targets = {code: None for code in ALL_CODES}
        for ws in reader.get_source_sheets(wb, parsed.sheet_names, "OPTDRV Overtime report"):
            reader._process_overtime_sheet(ws, parsed, targets, start, end)
        for record in reader.overtime_index.values():
            if not record.get("manual_blank"):
                entries.add((record["date"], self._text(record["employee_id"])))

    def _read_hris(self, path: str, hris: HrisSettings, start: str, end: str):
        """Return {(date, ID): overtime} for the non-zero days in the period."""
        wb = self.load_hris_wb(path)
        overtime: dict[tuple[str, str], float] = {}
        for ws in self.get_hris_source_sheets(wb):
            logger.info("Reading HRIS sheet: %s", ws.title, extra=log_parts("sheet", report="HRIS export", sheet=ws.title, company=""))
            header_dates = []
            for col in range(hris.first_date_col, ws.max_column + 1):
                try:
                    header_dates.append((col, format_date(ws.cell(row=hris.date_header_row, column=col).value, start)))
                except Exception:
                    continue
            start_col, end_col = self.find_period_columns(ws, "HRIS export", header_dates, hris.date_header_row, start, end)
            self.log_hris_rows_read(ws, hris, (start_col, end_col))

            for row in range(hris.data_start_row, ws.max_row + 1):
                check_cancelled()
                raw_id = ws.cell(row=row, column=hris.employee_id_col).value
                if not raw_id or not self._text(raw_id):  # skipped by the Overtime compare too
                    continue
                emp_id = self._text(raw_id)
                for col in range(start_col, end_col + 1):
                    date = ws.cell(row=hris.date_header_row, column=col).value
                    value = ws.cell(row=row, column=col).value
                    if not date or value in (None, "") or str(value).strip() == "":
                        continue
                    try:
                        hours = float(value)
                    except (TypeError, ValueError):
                        text = f'"{value}" in column {col} is not a number; skipped'
                        logger.warning('HRIS export (sheet "%s"): "%s" in row %s, column %s is not a number; skipped.',
                                       ws.title, value, row, col,
                                       extra=log_parts("row", sheet=ws.title, rows=f"Row {row}", id=emp_id, name="",
                                                       date=format_date(date, start), text=text))
                        continue
                    if hours == 0:
                        continue
                    key = (format_date(date, start), emp_id)
                    overtime[key] = overtime.get(key, 0) + hours
        return overtime

    def _last_data_row(self, ws: Worksheet, data_start_row: int, row_counter_col: int) -> int:
        for row in range(ws.max_row, data_start_row - 1, -1):
            value = ws.cell(row=row, column=row_counter_col).value
            if value is not None and str(value).strip() != "":
                return row
        return data_start_row

    # --- output -------------------------------------------------------------------------

    def _build_workbook(self, overtime_rows: list[tuple]) -> Workbook:
        wb = Workbook()
        ws = wb.active
        ws.title = SHEET_OVERTIME
        ws.append(["Tanggal", "Employee ID", "Nama Karyawan", "HRIS Overtime"])
        for emp_id, date, name, hours in overtime_rows:
            ws.append([date, emp_id, name, hours])
        if not overtime_rows:
            ws.append([NOTHING])
        self.formatter.format_worksheet(ws)
        return wb

    def _save(
        self, wb: Workbook, attendance_file: str, template_name: Optional[str], start: str, end: str,
        output_dir: Optional[str] = None,
    ) -> Path:
        begin_saving()  # stops here when cancelled; from here on the run can't be cancelled
        output_dir = self.get_output_dir(attendance_file, output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)  # as save_target_workbooks does for the other outputs
        period = start if start == end else f"{start} to {end}"
        path = output_dir / f"{period} {template_name or ''} Department Check .xlsx".replace("  ", " ")
        try:
            save_workbook_with_fallback(wb, path)
        except Exception as exc:
            raise WorkbookSaveError([(path, exc)], []) from exc
        return path
