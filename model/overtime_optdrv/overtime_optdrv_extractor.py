import logging
from typing import Optional
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet
from model.base_processor import OPTDRV_TWICE, BaseProcessor
from model.data_class.settings import OvertimeOptDrvSettings
from model.helper.date_utils import format_date
from model.helper.export_file_formatter import ExportFileFormatter, WorkbookType
from model.helper.save_utils import save_target_workbooks
from model.helper.cancel import check_cancelled
from model.helper.log_parts import parts as log_parts

logger = logging.getLogger(__name__)


class OvertimeOptdrvExtractor(BaseProcessor):
    def __init__(self, formatter: Optional[ExportFileFormatter] = None):
        super().__init__()
        self.formatter = formatter or ExportFileFormatter()
        self.seen_rows: list[tuple[str, int, str, str]] = []  # this run's rows, for check_repeated_rows
        
    def extract(
        self,
        settings: dict,
        date_start_str: str,
        date_end_str: str, 
        overtime_file: str,
        output_dir: Optional[str] = None,
    ):
        logger.info("Starting extraction for file: %s", overtime_file, extra=log_parts("start"))
        overtime_settings = self.apply_overtime_optdrv_settings(settings)
        source_wb = self.load_source_wb(overtime_file)
        output_dir = self.get_output_dir(overtime_file, output_dir)
        source_ws = self.get_source_sheets(source_wb, overtime_settings.sheet_names, "OPTDRV Overtime report")
        
        logger.info("Date Start: %s, Date End: %s", date_start_str, date_end_str, extra=log_parts("start"))
        
        targets = {
            code: self.formatter.prepare_workbook(code, WorkbookType.EXTRACT)
            for code, checked in overtime_settings.company_codes.items()
            if checked
        }

        self.seen_rows = []
        for ws in source_ws:
            self._process_source_sheet(ws, overtime_settings, targets, date_start_str, date_end_str)
            
        return save_target_workbooks(
            targets=targets,
            output_dir=output_dir,
            date_start_str=date_start_str,
            date_end_str=date_end_str,
            type_str="Overtime Optdrv",
            template_name=settings.get("template_name"),
            formatter=self.formatter,
        )
    
    def _process_source_sheet(
        self, 
        ws: Worksheet,
        settings: OvertimeOptDrvSettings,
        targets: dict[str, Workbook], 
        date_start_str: str, 
        date_end_str: str
    ) -> None:
        """Process a single source worksheet and populate target workbooks."""
        logger.info("Processing source sheet: %s", ws.title, extra=log_parts("sheet", report="OPTDRV Overtime report", sheet=ws.title, company=""))
        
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
        employees, _ = self.count_employees(ws, settings.data_start_row, last_data_row, settings.employee_id_col)
        self.log_rows_read(
            ws, settings.data_start_row, last_data_row, employees, columns=(start_col, end_col)
        )
        self.check_repeated_rows(
            ws, settings.data_start_row, last_data_row, settings.employee_id_col, settings.employee_name_col,
            self.seen_rows, "OPTDRV Overtime report", OPTDRV_TWICE
        )
        
        for row in range(settings.data_start_row, last_data_row + 1):
            check_cancelled()
            company_code = ws.cell(row=row, column=settings.company_code_col).value
            
            if not company_code or company_code not in targets:
                continue
            
            target_wb = targets[company_code]
            target_ws = target_wb.active
            
            employee_id = ws.cell(row=row, column=settings.employee_id_col).value
            employee_name = ws.cell(row=row, column=settings.employee_name_col).value
            
            for col in range(start_col, end_col + 1):
                date = None
                for hd_col, hd_date in header_dates:
                    if hd_col == col:
                        date = hd_date
                        break
                if not date:
                    continue
                
                overtime = ws.cell(row=row, column=col).value
                if overtime is None or str(overtime).strip() == "" or overtime == 0:
                    continue
                
                time_in = "07:00"
                time_out = "19:00"
                status = "Hadir (H)"
                
                target_ws.append([
                    date,
                    employee_id,
                    employee_name,
                    status,
                    overtime,
                    time_in,
                    time_out
                ])
        
