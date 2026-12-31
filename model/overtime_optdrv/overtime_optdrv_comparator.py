import logging
from typing import Optional
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet
from model.base_processor import OPTDRV_TWICE, BaseProcessor
from model.data_class.settings import HrisSettings, OvertimeOptDrvSettings
from model.helper.hris_templates import DEFAULT_HRIS_SETTINGS, HRIS_OVERTIME
from model.helper.date_utils import format_date
from model.helper.export_file_formatter import ExportFileFormatter, WorkbookType
from model.helper.save_utils import save_target_workbooks
from model.helper.cancel import check_cancelled
from model.helper.log_parts import parts as log_parts

logger = logging.getLogger(__name__)


class OvertimeOptdrvComparator(BaseProcessor):
    def __init__(self, formatter: Optional[ExportFileFormatter] = None):
        super().__init__()
        self.formatter = formatter or ExportFileFormatter()
        self.overtime_index: dict[str, dict] = {}
        self.seen_rows: list[tuple[str, int, str, str]] = []  # this run's rows, for check_repeated_rows

    def compare(
        self,
        settings: dict,
        date_start_str: str,
        date_end_str: str,
        overtime_file: str,
        hris_file: str,
        hris_settings: Optional[dict] = None,
        output_dir: Optional[str] = None,
    ) -> None:
        self.overtime_index = {}
        self.seen_rows = []

        overtime_settings = self.apply_overtime_optdrv_settings(settings)
        # The "HRIS" template's layout; without one (as in the tests), today's layout
        hris = self.apply_hris_settings(hris_settings or DEFAULT_HRIS_SETTINGS[HRIS_OVERTIME], HRIS_OVERTIME)
        source_wb = self.load_source_wb(overtime_file)
        hris_wb = self.load_hris_wb(hris_file)
        output_dir = self.get_output_dir(overtime_file, output_dir)
        source_ws = self.get_source_sheets(source_wb, overtime_settings.sheet_names, "OPTDRV Overtime report")
        hris_ws = self.get_hris_source_sheets(hris_wb)
        logger.info("Date Start: %s, Date End: %s", date_start_str, date_end_str, extra=log_parts("start"))
        
        targets = {
            code: self.formatter.prepare_workbook(code, WorkbookType.COMPARE)
            for code, checked in overtime_settings.company_codes.items()
            if checked
        }
        
        for ws in source_ws:
            self._process_overtime_sheet(ws, overtime_settings, targets, date_start_str, date_end_str)
        for ws in hris_ws:
            self._process_hris_sheet(ws, hris, date_start_str, date_end_str)
        
        self._print_overtime_index(self.overtime_index, targets)
        
        return save_target_workbooks(
            targets=targets,
            output_dir=output_dir,
            date_start_str=date_start_str,
            date_end_str=date_end_str,
            type_str="Overtime Optdrv Comparison",
            template_name=settings.get("template_name"),
            formatter=self.formatter,
        )
        
    def _process_overtime_sheet(
        self, 
        ws: Worksheet,
        settings: OvertimeOptDrvSettings,
        targets: dict[str, Workbook], 
        date_start_str: str, 
        date_end_str: str
    ) -> None:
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
            
            employee_id = ws.cell(row=row, column=settings.employee_id_col).value
            employee_name = ws.cell(row=row, column=settings.employee_name_col).value
            if not employee_id:
                continue
            
            for col in range(start_col, end_col + 1):
                date = ws.cell(row=settings.date_header_row, column=col).value
                overtime = ws.cell(row=row, column=col).value
                
                if not date:
                    continue

                time_in = "07:00"
                time_out = "19:00"
                status = "Hadir (H)"

                formatted_date = format_date(date, date_start_str)
                key = f"{formatted_date}_{employee_id}"

                # Blank day: keep a placeholder, written out only if HRIS has overtime
                if overtime in (None, "", " "):
                    if key not in self.overtime_index:
                        self.overtime_index[key] = {
                            "manual_blank": True,
                            "hris_overtime": 0,
                            "date": formatted_date,
                            "employee_id": employee_id,
                            "employee_name": employee_name,
                            "status": status,
                            "overtime": None,
                            "time_in": time_in,
                            "time_out": time_out,
                            "notes": "",
                            "company_code": company_code
                        }
                    continue
                record = {
                    "hris_overtime": 0,
                    "date": formatted_date,
                    "employee_id": employee_id,
                    "employee_name": employee_name,
                    "status": status,
                    "overtime": float(overtime),
                    "time_in": time_in,
                    "time_out": time_out,
                    "notes": "",
                    "company_code": company_code
                }
            
                existing = self.overtime_index.get(key)
                if existing and not existing.get("manual_blank"):
                    existing["overtime"] += float(overtime)
                else:
                    self.overtime_index[key] = record
                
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
        
        for row in range(hris.data_start_row, ws.max_row + 1):
            check_cancelled()
            employee_id_raw = ws.cell(row=row, column=hris.employee_id_col).value
            if not employee_id_raw:
                continue
            employee_id = str(employee_id_raw).strip()
            
            for col in range(start_col, end_col + 1):
                overtime = ws.cell(row=row, column=col).value
                date = ws.cell(row=hris.date_header_row, column=col).value
                
                if not date:
                    continue
                if not overtime or str(overtime).strip() == "":
                    overtime = 0
                    
                formatted_date = format_date(date, date_start_str)
                employee_id_str = str(employee_id).strip()
                key = f"{formatted_date}_{employee_id_str}"
                matched_overtime_record = self.overtime_index.get(key)

                if matched_overtime_record:
                    matched_overtime_record["hris_overtime"] += float(overtime)
    
    def _print_overtime_index(self, overtime_index: dict[str, dict], targets: dict[str, Workbook]):
        for key, record in overtime_index.items():
            target_ws = targets[record["company_code"]].active
            if record.get("manual_blank"):
                # Blank in the manual report: listed only when HRIS has overtime
                if record["hris_overtime"] == 0:
                    continue
                target_ws.append([
                    None,
                    record["hris_overtime"],
                    0 - record["hris_overtime"],
                    record["date"],
                    record["employee_id"],
                    record["employee_name"],
                    record["status"],
                    None,
                    record["time_in"],
                    record["time_out"],
                    record["notes"]
                ])
                continue
            target_ws.append([
                record["overtime"],
                record["hris_overtime"],
                record["overtime"]-record["hris_overtime"],
                record["date"],
                record["employee_id"],
                record["employee_name"],
                record["status"],
                record["overtime"],
                record["time_in"],
                record["time_out"],
                record["notes"]
            ])   
    