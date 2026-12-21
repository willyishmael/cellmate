import logging
from pathlib import Path
from typing import Optional

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from model.base_processor import BaseProcessor
from model.data_class.settings import AttendanceSettings, HrisSettings
from model.helper.date_utils import format_date
from model.helper.export_file_formatter import ExportFileFormatter
from model.helper.hris_templates import DEFAULT_HRIS_SETTINGS, HRIS_OVERTIME
from model.helper.save_utils import WorkbookSaveError, save_workbook_with_fallback
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime_optdrv.overtime_optdrv_comparator import OvertimeOptdrvComparator

logger = logging.getLogger(__name__)

ALL_CODES = ("PM", "PTM", "TMP")  # the whole department, whatever the templates upload

SHEET_OVERTIME = "Overtime not in reports"
SHEET_NOT_IN_HRIS = "Not in HRIS"
NOTHING = "Nothing to report."


class DepartmentChecker(BaseProcessor):
    """Check a department's manual reports against the HRIS overtime export.

    The attendance report's employee IDs define the department. The check lists:
    - HRIS overtime for a department employee on a day with no entry in the
      overtime or OPTDRV Overtime report;
    - employee IDs in any of the reports that have no row in the HRIS export.
    IDs on the attendance template's ignore list are left out everywhere.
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
        logger.info("Starting department check...")

        attendance = self.apply_attendance_settings(attendance_settings)
        hris = self.apply_hris_settings(hris_settings or DEFAULT_HRIS_SETTINGS[HRIS_OVERTIME], HRIS_OVERTIME)
        ignored = set(attendance.ignore_list)

        # Department employees: ID -> name, from the attendance report
        department = self._read_attendance(attendance_file, attendance, date_start_str, date_end_str)

        # Overtime entries in the manual reports: (date, ID), and the IDs found in each report
        entries: set[tuple[str, str]] = set()
        found_in: dict[str, list[str]] = {emp_id: ["Attendance"] for emp_id in department}
        names = dict(department)
        if overtime_file:
            for emp_id, name in self._read_overtime(overtime_settings, overtime_file, date_start_str, date_end_str, entries):
                self._note(found_in, names, emp_id, name, "Overtime")
        if optdrv_file:
            for emp_id, name in self._read_optdrv(optdrv_settings, optdrv_file, date_start_str, date_end_str, entries):
                self._note(found_in, names, emp_id, name, "OPTDRV Overtime")

        hris_ids, hris_overtime = self._read_hris(hris_file, hris, date_start_str, date_end_str)

        overtime_rows = sorted(
            (emp_id, date, department[emp_id], hours)
            for (date, emp_id), hours in hris_overtime.items()
            if emp_id in department and emp_id not in ignored and (date, emp_id) not in entries
        )
        missing_rows = sorted(
            (emp_id, names.get(emp_id, ""), ", ".join(reports))
            for emp_id, reports in found_in.items()
            if emp_id not in hris_ids and emp_id not in ignored
        )
        logger.info("Overtime not in reports: %s day(s). Not in HRIS: %s employee(s).",
                    len(overtime_rows), len(missing_rows))

        wb = self._build_workbook(overtime_rows, missing_rows)
        return self._save(wb, attendance_file, attendance_settings.get("template_name"), date_start_str, date_end_str, output_dir)

    # --- reading ------------------------------------------------------------------------

    def _read_attendance(self, path: str, settings: AttendanceSettings, start: str, end: str) -> dict[str, str]:
        """Employee ID -> name for every row of the attendance report, ignored IDs included."""
        wb = self.load_source_wb(path)
        employees: dict[str, str] = {}
        for ws in self.get_source_sheets(wb, settings.sheet_names):
            logger.info("Reading attendance sheet: %s", ws.title)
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
            self.find_period_columns(ws, "manual report", header_dates, settings.date_header_row, start, end)

            for row in range(settings.data_start_row, last_data_row + 1):
                raw_id = ws.cell(row=row, column=settings.employee_id_col).value
                if not raw_id or not self._text(raw_id):  # skipped by the Attendance compare too (e.g. 0)
                    continue
                emp_id = self._text(raw_id)
                name = ws.cell(row=row, column=settings.employee_name_col).value
                if emp_id not in settings.ignore_list:
                    self.check_employee_name(ws, row, settings.employee_name_col, name)
                employees.setdefault(emp_id, self._text(name))
        return employees

    def _read_overtime(self, settings: dict, path: str, start: str, end: str, entries: set):
        """Yield (ID, name) for each employee in the overtime report; add its entries to `entries`.

        Read by the Overtime compare's own rules, so both agree on what an entry is.
        """
        reader = OvertimeComparator(self.formatter)
        parsed = reader.apply_overtime_settings(settings)
        wb = reader.load_source_wb(path)
        targets = {code: None for code in ALL_CODES}
        for ws in reader.get_source_sheets(wb, parsed.sheet_names):
            reader._process_overtime_sheet(ws, parsed, targets, start, end)
        for record in reader.overtime_index.values():
            entries.add((record["date"], self._text(record["employee_id"])))
        for emp_id, info in reader.report_employees.items():
            yield self._text(emp_id), self._text(info.get("name"))

    def _read_optdrv(self, settings: dict, path: str, start: str, end: str, entries: set):
        """Yield (ID, name) for each employee in the OPTDRV Overtime report; add its entries to `entries`."""
        reader = OvertimeOptdrvComparator(self.formatter)
        parsed = reader.apply_overtime_optdrv_settings(settings)
        wb = reader.load_source_wb(path)
        targets = {code: None for code in ALL_CODES}
        for ws in reader.get_source_sheets(wb, parsed.sheet_names):
            reader._process_overtime_sheet(ws, parsed, targets, start, end)
        seen = set()
        for record in reader.overtime_index.values():
            emp_id = self._text(record["employee_id"])
            if not record.get("manual_blank"):
                entries.add((record["date"], emp_id))
            if emp_id not in seen:
                seen.add(emp_id)
                yield emp_id, self._text(record.get("employee_name"))

    def _read_hris(self, path: str, hris: HrisSettings, start: str, end: str):
        """Return (every employee ID in the export, {(date, ID): overtime} for non-zero days in the period)."""
        wb = self.load_hris_wb(path)
        ids: set[str] = set()
        overtime: dict[tuple[str, str], float] = {}
        for ws in self.get_hris_source_sheets(wb):
            logger.info("Reading HRIS sheet: %s", ws.title)
            header_dates = []
            for col in range(hris.first_date_col, ws.max_column + 1):
                try:
                    header_dates.append((col, format_date(ws.cell(row=hris.date_header_row, column=col).value, start)))
                except Exception:
                    continue
            start_col, end_col = self.find_period_columns(ws, "HRIS export", header_dates, hris.date_header_row, start, end)

            for row in range(hris.data_start_row, ws.max_row + 1):
                raw_id = ws.cell(row=row, column=hris.employee_id_col).value
                if not raw_id or not self._text(raw_id):  # skipped by the Overtime compare too
                    continue
                emp_id = self._text(raw_id)
                ids.add(emp_id)
                for col in range(start_col, end_col + 1):
                    date = ws.cell(row=hris.date_header_row, column=col).value
                    value = ws.cell(row=row, column=col).value
                    if not date or value in (None, "") or str(value).strip() == "":
                        continue
                    try:
                        hours = float(value)
                    except (TypeError, ValueError):
                        logger.warning('HRIS export (sheet "%s"): "%s" in row %s, column %s is not a number; skipped.',
                                       ws.title, value, row, col)
                        continue
                    if hours == 0:
                        continue
                    key = (format_date(date, start), emp_id)
                    overtime[key] = overtime.get(key, 0) + hours
        return ids, overtime

    def _last_data_row(self, ws: Worksheet, data_start_row: int, row_counter_col: int) -> int:
        for row in range(ws.max_row, data_start_row - 1, -1):
            value = ws.cell(row=row, column=row_counter_col).value
            if value is not None and str(value).strip() != "":
                return row
        return data_start_row

    @staticmethod
    def _note(found_in: dict, names: dict, emp_id: str, name: str, report: str) -> None:
        if not emp_id:
            return
        reports = found_in.setdefault(emp_id, [])
        if report not in reports:
            reports.append(report)
        names.setdefault(emp_id, name)

    # --- output -------------------------------------------------------------------------

    def _build_workbook(self, overtime_rows: list[tuple], missing_rows: list[tuple]) -> Workbook:
        wb = Workbook()
        ws = wb.active
        ws.title = SHEET_OVERTIME
        ws.append(["Tanggal", "Employee ID", "Nama Karyawan", "HRIS Overtime"])
        for emp_id, date, name, hours in overtime_rows:
            ws.append([date, emp_id, name, hours])
        if not overtime_rows:
            ws.append([NOTHING])

        ws = wb.create_sheet(SHEET_NOT_IN_HRIS)
        ws.append(["Employee ID", "Nama Karyawan", "Found In"])
        for row in missing_rows:
            ws.append(list(row))
        if not missing_rows:
            ws.append([NOTHING])

        for sheet in wb.worksheets:
            self.formatter.format_worksheet(sheet)
        return wb

    def _save(
        self, wb: Workbook, attendance_file: str, template_name: Optional[str], start: str, end: str,
        output_dir: Optional[str] = None,
    ) -> Path:
        output_dir = self.get_output_dir(attendance_file, output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)  # as save_target_workbooks does for the other outputs
        period = start if start == end else f"{start} to {end}"
        path = output_dir / f"{period} {template_name or ''} Department Check .xlsx".replace("  ", " ")
        try:
            save_workbook_with_fallback(wb, path)
        except Exception as exc:
            raise WorkbookSaveError([(path, exc)], []) from exc
        return path
