import logging
from typing import Optional
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet
from model.base_processor import BaseProcessor
from model.data_class.settings import OvertimeSettings
from model.helper.export_file_formatter import ExportFileFormatter, WorkbookType
from model.helper.save_utils import save_target_workbooks
from model.helper.date_utils import format_date, try_parse_date
from model.helper.cancel import check_cancelled
from model.helper.log_parts import parts as log_parts

logger = logging.getLogger(__name__)

class OvertimeExtractor(BaseProcessor):
    def __init__(
        self,
        formatter: Optional[ExportFileFormatter]= None
    ):
        super().__init__()
        self.formatter = formatter or ExportFileFormatter()
        
    def extract(
        self,
        settings: dict,
        date_start_str: str,
        date_end_str: str, 
        overtime_file: str,
        output_dir: Optional[str] = None,
    ):
        logger.info("Starting extraction for file: %s", overtime_file, extra=log_parts("start"))
        overtime_settings = self.apply_overtime_settings(settings)
        source_wb = self.load_source_wb(overtime_file)
        output_dir = self.get_output_dir(overtime_file, output_dir)
        source_ws = self.get_source_sheets(source_wb, overtime_settings.sheet_names, "Overtime report")
        logger.info("Date Start: %s, Date End: %s", date_start_str, date_end_str, extra=log_parts("start"))
        
        targets = {
            code: self.formatter.prepare_workbook(code, WorkbookType.EXTRACT)
            for code, checked in overtime_settings.company_codes.items()
            if checked
        }

        self.warn_ticked_companies_without_sheet(source_ws, targets)
        overtime_index = self._process_source_sheet(source_ws, overtime_settings, targets, date_start_str, date_end_str)
        self._print_overtime_index(overtime_index, targets)
        
        return save_target_workbooks(
            targets=targets,
            output_dir=output_dir,
            date_start_str=date_start_str,
            date_end_str=date_end_str,
            type_str="Overtime",
            template_name=settings.get("template_name"),
            formatter=self.formatter,
        )
        
    def _process_source_sheet(
        self, 
        source_ws: list[Worksheet],
        settings: OvertimeSettings,
        target_ws: dict[str, Workbook],
        date_start_str: str, 
        date_end_str: str
    ) -> dict[str, dict]:
        overtime_index: dict[str, dict] = {}
        seen_blocks: list[tuple[str, int, str, str]] = []  # every sheet's employee blocks, for check_repeated_employees
        for ws in source_ws:
            # Determine company code by ws title
            ws_title = ws.title
            company_code = self._company_code_from_sheet_title(ws_title)
            logger.info("Processing sheet: %s for company code: %s", ws.title, company_code,
                        extra=log_parts("sheet", report="Overtime report", sheet=ws.title, company=company_code or ""))
            
            # No company code in the title, or the company isn't ticked: skip the sheet, as Compare does
            if not company_code:
                continue
            if company_code not in target_ws:
                continue
            
            # Find last non-empty cell in row_counter_col, from bottom up
            last_data_row = settings.data_start_row
            for row in range(ws.max_row, settings.data_start_row - 1, -1):
                value = ws.cell(row=row, column=settings.row_counter_col).value
                if value is not None and str(value).strip() != "":
                    last_data_row = row
                    break
            
            # Initialize persistent variables
            employee_id = ""
            employee_name = ""
            notes = ""

            # Rows with an ID start a new employee -> (ID, name); stops if the first data row has no ID
            blocks = self.find_overtime_blocks(ws, settings, last_data_row)
            self.log_rows_read(
                ws, settings.data_start_row, last_data_row, len(blocks), unit="employee block"
            )
            self.check_repeated_employees(ws, blocks, seen_blocks)

            for row in range(settings.data_start_row, last_data_row + 1):
                check_cancelled()
                if row in blocks:
                    employee_id, employee_name = blocks[row]
                    notes = ""  # a new employee doesn't inherit the previous one's Keterangan

                date = ws.cell(row=row, column=settings.date_col).value
                shift = ws.cell(row=row, column=settings.shift_col).value
                overtime = ws.cell(row=row, column=settings.ovt_col).value
                overtime_hours = ws.cell(row=row, column=settings.ovt_hour_col).value
                # Check the whole report, not only the selected dates (warn only)
                self.check_overtime_row(ws, row, settings, f"{employee_id} {employee_name}".strip(), date_start_str, date_end_str)
                
                _id = str(ws.cell(row=row, column=settings.employee_id_col).value).strip()
                _name = str(ws.cell(row=row, column=settings.employee_name_col).value).strip()
                _notes = str(ws.cell(row=row, column=settings.notes_col).value).strip()
                
                # Parse date as a date object and compare ranges using dates
                formatted_date = format_date(date, date_start_str)
                parsed_date = try_parse_date(formatted_date)
                if parsed_date is None:
                    continue
                
                try:
                    start_dt = try_parse_date(date_start_str) or parsed_date
                    end_dt = try_parse_date(date_end_str) or parsed_date
                except Exception:
                    start_dt = parsed_date
                    end_dt = parsed_date
                
                # Update persistent variables if current row has new values
                none = (None, "", "None")
                employee_id = _id if _id not in none else employee_id
                employee_name = _name if _name not in none else employee_name
                if _notes not in none:
                    notes = _notes
                elif not settings.empty_notes_use_the_row_above:
                    notes = ""  # an empty Keterangan stays empty
                status, timein, timeout = self.map_status_by_shift(shift)

                # Skip rows outside date range or with invalid data
                if not (start_dt <= parsed_date <= end_dt):
                    continue
                
                if not shift or not overtime or not overtime_hours:
                    continue

                key = f"{formatted_date}_{employee_id}"
                if key in overtime_index:
                    overtime_index[key]["overtime"] += overtime
                    self.add_note(overtime_index[key]["notes"], notes)  # the day's notes, joined
                    continue
                    
                overtime_index[key] = {
                    "date": formatted_date,
                    "employee_id": employee_id,
                    "employee_name": employee_name,
                    "status": status,
                    "overtime": overtime,
                    "timein": timein,
                    "timeout": timeout,
                    "notes": [notes] if notes else [],  # joined with "; " in the output
                    "company_code": company_code
                }
                
        return overtime_index
            
    def _print_overtime_index(self, overtime_index: dict[str, dict], targets: dict[str, Workbook]):
        for key, record in overtime_index.items():
            target_ws = targets[record["company_code"]].active
            target_ws.append([
                record["date"],
                record["employee_id"],
                record["employee_name"],
                record["status"],
                record["overtime"],
                record["timein"],
                record["timeout"],
                "; ".join(record["notes"]),
            ])
            
        
        
        