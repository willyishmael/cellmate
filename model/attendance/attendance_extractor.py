import logging
from typing import Optional
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet
from model.base_processor import ATTENDANCE_TWICE, BaseProcessor
from model.data_class.settings import AttendanceSettings
from model.helper.date_utils import format_date
from model.helper.export_file_formatter import ExportFileFormatter, WorkbookType
from model.helper.save_utils import save_target_workbooks
from model.helper.cancel import check_cancelled
from model.helper.log_parts import parts as log_parts

logger = logging.getLogger(__name__)

class AttendanceExtractor(BaseProcessor):
    """Class to handle attendance extraction from Excel files."""
    def __init__(self, formatter: Optional[ExportFileFormatter] = None):
        super().__init__()
        self.formatter = formatter or ExportFileFormatter()
        self.seen_rows: list[tuple[str, int, str, str]] = []  # this run's rows, for check_repeated_rows
    
    def extract(
        self, 
        settings: dict, 
        date_start_str: str, 
        date_end_str: str, 
        file: str,
        output_dir: Optional[str] = None,
    ) -> None:
        """Run the extraction process with given settings and file."""
        logger.info("Starting extraction process...", extra=log_parts("start"))
        attendance_settings = self.apply_attendance_settings(settings)
        source_wb = self.load_source_wb(file)
        output_dir = self.get_output_dir(file, output_dir)
        source_ws = self.get_source_sheets(source_wb, attendance_settings.sheet_names, "Attendance report")
        
        # Prepare target workbooks for each selected company code
        targets = {
            code: self.formatter.prepare_workbook(code, WorkbookType.EXTRACT)
            for code, checked in attendance_settings.company_codes.items()
            if checked
        }
        
        self.seen_rows = []
        for ws in source_ws:
            self._process_source_sheet(ws, attendance_settings, targets, date_start_str, date_end_str)
            
        return save_target_workbooks(
            targets=targets,
            output_dir=output_dir,
            date_start_str=date_start_str,
            date_end_str=date_end_str,
            type_str="Attendance",
            template_name=settings.get("template_name"),
            formatter=self.formatter,
        )
    
    def _process_source_sheet(
        self, 
        ws: Worksheet,
        settings: AttendanceSettings,
        targets: dict[str, Workbook], 
        date_start_str: str, 
        date_end_str: str
    ) -> None:
        logger.info("Processing sheet: %s", ws.title, extra=log_parts("sheet", report="Attendance report", sheet=ws.title, company=""))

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
            employee_id_raw = ws.cell(row=row, column=settings.employee_id_col).value
            if not employee_id_raw:
                continue
            
            employee_id = str(employee_id_raw).strip()
            if employee_id in settings.ignore_list:
                continue
            
            employee_name_raw = ws.cell(row=row, column=settings.employee_name_col).value
            self.check_employee_name(ws, row, settings.employee_name_col, employee_name_raw)
            employee_name = str(employee_name_raw).strip()
            
            company_code_raw = ws.cell(row=row, column=settings.company_code_col).value
            company_code = str(company_code_raw).strip()
            if not company_code or company_code not in targets:
                continue

            for col in range(start_col, end_col + 1):
                code = ws.cell(row=row, column=col).value
                date_raw = ws.cell(row=settings.date_header_row, column=col).value
                date = ws.cell(row=settings.date_header_row, column=col).value
                if not code or date_raw is None :
                    continue
                
                if settings.time_off_only and code in {"H", "HM"}:
                    continue

                status, timein, timeout = self.map_status_by_code(code)
                if status == "":
                    continue
                
                formatted_date = format_date(date_raw, date_start_str)
                ws_target = targets[company_code].active
                ws_target.append([
                    formatted_date,
                    employee_id,
                    employee_name or "",
                    status,
                    0,  # Overtime
                    timein,
                    timeout
                ])