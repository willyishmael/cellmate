import logging
from typing import Optional
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet
from model.base_processor import ATTENDANCE_TWICE, BaseProcessor
from model.data_class.settings import AttendanceSettings, HrisSettings
from model.helper.hris_templates import DEFAULT_HRIS_SETTINGS, HRIS_ATTENDANCE
from model.helper.date_utils import format_date
from model.helper.export_file_formatter import ExportFileFormatter, WorkbookType
from model.helper.save_utils import save_target_workbooks
from model.helper.cancel import check_cancelled
from model.helper.log_parts import parts as log_parts

logger = logging.getLogger(__name__)

class AttendanceComparator(BaseProcessor):
    """
    Compare Attendance data (from extracted report) with HRIS export.
    Outputs differences such as missing uploads or mismatched attendance codes.
    """
    
    def __init__(self, formatter: Optional[ExportFileFormatter] = None):
        super().__init__()
        self.formatter = formatter or ExportFileFormatter()
        self.attendance_index: dict[str, dict] = {} # key -> record
        self.duplicates = [] # optional list to collect duplicates
        self.seen_rows: list[tuple[str, int, str, str]] = []  # this run's rows, for check_repeated_rows
    
    def compare(
        self, 
        settings: dict, 
        date_start_str: str, 
        date_end_str: str, 
        attendance_file: str,
        hris_file: str,
        hris_settings: Optional[dict] = None,
        output_dir: Optional[str] = None,
    ) -> None:
        """Run the comparison process with given settings and files."""
        logger.info("Starting comparison process...", extra=log_parts("start"))
        
        # Clear previous comparison data
        self.attendance_index.clear()
        self.duplicates.clear()
        self.seen_rows = []
        
        attendance_settings = self.apply_attendance_settings(settings)
        # The "HRIS" template's layout; without one (as in the tests), today's layout
        hris = self.apply_hris_settings(hris_settings or DEFAULT_HRIS_SETTINGS[HRIS_ATTENDANCE], HRIS_ATTENDANCE)
        source_wb = self.load_source_wb(attendance_file)
        hris_wb = self.load_hris_wb(hris_file)
        output_dir = self.get_output_dir(attendance_file, output_dir)
        source_ws = self.get_source_sheets(source_wb, attendance_settings.sheet_names, "Attendance report")
        hris_ws = self.get_hris_source_sheets(hris_wb)
        
        logger.info("Preparing target workbooks...", extra=log_parts("start"))
        
        # Prepare target workbooks for each selected company code
        targets = {
            code: self.formatter.prepare_workbook(code, WorkbookType.COMPARE)
            for code, checked in attendance_settings.company_codes.items()
            if checked
        }

        logger.info("Target workbooks prepared. Company codes: %s", list(targets.keys()), extra=log_parts("start"))
        # Process attendance and HRIS sheets
        for ws in source_ws:
            self._process_attendance_sheet(ws, attendance_settings, targets, date_start_str, date_end_str)
        for ws in hris_ws:
            self._process_hris_sheet(ws, hris, date_start_str, date_end_str)
            
        self._build_attendance_comparison_row(self.attendance_index, targets)
            
        return save_target_workbooks(
            targets=targets,
            output_dir=output_dir,
            date_start_str=date_start_str,
            date_end_str=date_end_str,
            type_str="Attendance Comparison",
            template_name=settings.get("template_name"),
            formatter=self.formatter,
        )
    
    def _process_attendance_sheet(
        self, 
        ws: Worksheet, 
        settings: AttendanceSettings,
        targets: dict[str, Workbook],
        date_start_str: str, 
        date_end_str: str
    ) -> None:
        logger.info("Processing attendance sheet: %s", ws.title, extra=log_parts("sheet", report="Attendance report", sheet=ws.title, company=""))
        
        # Find last non-empty cell in row_counter_col, from bottom up
        last_data_row = settings.data_start_row
        for row in range(ws.max_row, settings.data_start_row - 1, -1):
            value = ws.cell(row=row, column=settings.row_counter_col).value
            if value is not None and str(value).strip() != "":
                last_data_row = row
                break
        
        # Extract dates from header row
        header_dates = []
        for col in range(settings.company_code_col + 1, ws.max_column + 1):
            cell_value = ws.cell(row=settings.date_header_row, column=col).value
            try:
                date = format_date(cell_value, date_start_str)
                header_dates.append((col, date))
            except Exception:
                continue
            
        # Warn about date row cells that aren't dates or skip a day (warn only)
        self.warn_header_dates(ws, settings.date_header_row, settings.company_code_col + 1, date_start_str)

        # Find the period's start and end columns; stop if either date is missing
        start_col, end_col = self.find_period_columns(
            ws, "manual report", header_dates, settings.date_header_row, date_start_str, date_end_str
        )
            
        employees, ignored = self.count_employees(
            ws, settings.data_start_row, last_data_row, settings.employee_id_col, settings.ignore_list
        )
        self.log_rows_read(
            ws, settings.data_start_row, last_data_row, employees, ignored, (start_col, end_col)
        )
        self.check_repeated_rows(
            ws, settings.data_start_row, last_data_row, settings.employee_id_col, settings.employee_name_col,
            self.seen_rows, "Attendance report", ATTENDANCE_TWICE, settings.ignore_list
        )
        
        # Process each row of data
        for row in range(settings.data_start_row, last_data_row + 1):
            check_cancelled()
            employee_id = ws.cell(row=row, column=settings.employee_id_col).value
            employee_name = ws.cell(row=row, column=settings.employee_name_col).value
            company_code = ws.cell(row=row, column=settings.company_code_col).value

            if not employee_id or str(employee_id).strip() in settings.ignore_list:
                continue
            self.check_employee_name(ws, row, settings.employee_name_col, employee_name)

            if company_code not in targets:
                continue

            for col in range(start_col, end_col + 1):
                code = ws.cell(row=row, column=col).value
                date = ws.cell(row=settings.date_header_row, column=col).value
                if not date:
                    continue

                formatted_date = format_date(date, date_start_str)
                employee_id_str = str(employee_id).strip()

                key = f"{formatted_date}_{employee_id_str}"

                # Blank day: keep a placeholder, written out only if HRIS has a value
                if not code or str(code).strip() == "":
                    if key not in self.attendance_index:
                        self.attendance_index[key] = {
                            "manual_blank": True,
                            "hris_status": "",
                            "date": formatted_date,
                            "employee_id": employee_id_str,
                            "employee_name": employee_name or "",
                            "company_code": company_code,
                            "status_code": "",
                            "status": "",
                            "overtime": "",
                            "timein": "",
                            "timeout": "",
                            "notes": "",
                        }
                    continue

                status, timein, timeout = self.map_status_by_code(code)
                
                record = {
                    "hris_status":"",
                    "date": formatted_date,
                    "employee_id": employee_id_str,
                    "employee_name": employee_name or "",
                    "company_code": company_code,
                    "status_code": code,
                    "status": status,
                    "overtime": 0,
                    "timein": timein,
                    "timeout": timeout,
                    "notes": ""
                }
                
                existing = self.attendance_index.get(key)
                if existing and not existing.get("manual_blank"):
                    self.duplicates.append(record)
                else:
                    self.attendance_index[key] = record

                
    def _process_hris_sheet(
        self, 
        ws: Worksheet,
        hris: HrisSettings,
        date_start_str: str, 
        date_end_str: str
    ) -> None:
        logger.info("Processing HRIS sheet: %s", ws.title, extra=log_parts("sheet", report="HRIS export", sheet=ws.title, company=""))
        
        # Extract dates from header row
        header_dates = []
        for col in range(hris.first_date_col, ws.max_column + 1):
            cell_value = ws.cell(row=hris.date_header_row, column=col).value
            try:
                date = format_date(cell_value, date_start_str)
                header_dates.append((col, date))
            except Exception:
                continue
            
        # Find the period's start and end columns; stop if either date is missing
        start_col, end_col = self.find_period_columns(
            ws, "HRIS export", header_dates, hris.date_header_row, date_start_str, date_end_str
        )
        self.log_hris_rows_read(ws, hris, (start_col, end_col))

        # Process each row of data
        for row in range(hris.data_start_row, ws.max_row + 1):
            check_cancelled()
            employee_id = ws.cell(row=row, column=hris.employee_id_col).value

            for col in range(start_col, end_col + 1):
                date = ws.cell(row=hris.date_header_row, column=col).value
                status = ws.cell(row=row, column=col).value
                if not status or str(status).strip() == "" or not date:
                    continue
                
                formatted_date = format_date(date, date_start_str)
                employee_id_str = str(employee_id).strip()
                key = f"{formatted_date}_{employee_id_str}"
                matched_record = self.attendance_index.get(key)
                
                if matched_record:
                    matched_record["hris_status"] = status

    def _build_attendance_comparison_row(
        self, 
        attendance_index: dict[str, dict], 
        targets: dict[str, Workbook]
    ) -> None:
        for key, record in attendance_index.items():
            # Blank in the manual report and empty in HRIS: nothing to report
            if record.get("manual_blank") and not record.get("hris_status"):
                continue
            company_code = record.get("company_code")
            ws_target = targets.get(company_code).active
            ws_target.append([
                record.get("status"),  # Manual
                record.get("hris_status"),  # HRIS
                record.get("status") == record.get("hris_status"),  # Difference
                record.get("date"),
                record.get("employee_id"),
                record.get("employee_name"),
                record.get("status"),
                record.get("overtime"),
                record.get("timein"),
                record.get("timeout"),
                record.get("notes"),
            ])

        