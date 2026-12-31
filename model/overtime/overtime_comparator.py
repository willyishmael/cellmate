import logging
from typing import Optional
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet
from model.base_processor import BaseProcessor
from model.data_class.settings import HrisSettings, OvertimeSettings
from model.helper.hris_templates import DEFAULT_HRIS_SETTINGS, HRIS_OVERTIME
from model.helper.export_file_formatter import ExportFileFormatter, WorkbookType
from model.helper.save_utils import save_target_workbooks
from model.helper.date_utils import format_date, try_parse_date
from model.helper.cancel import check_cancelled
from model.helper.log_parts import parts as log_parts
from model.helper.overtime_row_check import payroll_period
from model.helper.overtime_totals_check import (
    BlockTotal, HrisTotals, check_totals, read_block_totals, read_hris_totals, why_not_checked,
)

logger = logging.getLogger(__name__)

class OvertimeComparator(BaseProcessor):
    def __init__(self, formatter: Optional[ExportFileFormatter] = None):
        super().__init__()
        self.formatter = formatter or ExportFileFormatter()
        self.overtime_index: dict[str, dict] = {}
        # Employees in the manual report, in report order: ID -> {name, company_code}
        self.report_employees: dict[str, dict] = {}
        # HRIS overtime on days with no manual row, for employees in the report
        self.hris_only: dict[str, dict] = {}
        # Every sheet's employee blocks, for check_repeated_employees
        self.seen_blocks: list[tuple[str, int, str, str]] = []
        # Every block's total, for _check_totals
        self.block_totals: list[BlockTotal] = []
        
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
        self.report_employees = {}
        self.hris_only = {}
        self.seen_blocks = []
        self.block_totals = []
        
        overtime_settings = self.apply_overtime_settings(settings)
        # The "HRIS" template's layout; without one (as in the tests), today's layout
        hris = self.apply_hris_settings(hris_settings or DEFAULT_HRIS_SETTINGS[HRIS_OVERTIME], HRIS_OVERTIME)
        source_wb = self.load_source_wb(overtime_file)
        hris_wb = self.load_hris_wb(hris_file)
        output_dir = self.get_output_dir(overtime_file, output_dir)
        source_ws = self.get_source_sheets(source_wb, overtime_settings.sheet_names, "Overtime report")
        hris_ws = self.get_hris_source_sheets(hris_wb)
        
        logger.info("Date Start: %s, Date End: %s", date_start_str, date_end_str, extra=log_parts("start"))
        
        targets = {
            code: self.formatter.prepare_workbook(code, WorkbookType.COMPARE)
            for code, checked in overtime_settings.company_codes.items()
            if checked
        }

        self.warn_ticked_companies_without_sheet(source_ws, targets)
        for ws in source_ws:
            self._process_overtime_sheet(ws, overtime_settings, targets, date_start_str, date_end_str)
        for ws in hris_ws:
            self._process_hris_sheet(ws, hris, date_start_str, date_end_str)
        self._check_totals(hris_ws, overtime_settings, hris, date_start_str, date_end_str)
        
        self._print_overtime_index(self.overtime_index, targets)
            
        return save_target_workbooks(
            targets=targets,
            output_dir=output_dir,
            date_start_str=date_start_str,
            date_end_str=date_end_str,
            type_str="Overtime Comparison",
            template_name=settings.get("template_name"),
            formatter=self.formatter,
        )
        
    def _process_overtime_sheet(
        self, 
        ws: Worksheet,
        settings: OvertimeSettings,
        targets: dict[str, Workbook],
        date_start_str: str, 
        date_end_str: str
    ) -> None:
        # Determine company code by ws title
        ws_title = ws.title
        sheet_company_code = self._company_code_from_sheet_title(ws_title)
        logger.info("Processing sheet: %s for company code: %s", ws.title, sheet_company_code,
                    extra=log_parts("sheet", report="Overtime report", sheet=ws.title, company=sheet_company_code or ""))
            
        if not sheet_company_code:
            return
        if sheet_company_code not in targets:
            return
            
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
        self.check_repeated_employees(ws, blocks, self.seen_blocks)
        self.block_totals += read_block_totals(ws, settings, blocks, last_data_row, date_start_str)

        for row in range(settings.data_start_row, last_data_row + 1):
            check_cancelled()
            if row in blocks:
                employee_id, employee_name = blocks[row]
                notes = ""  # a new employee doesn't inherit the previous one's Keterangan
                self.report_employees.setdefault(
                    employee_id, {"name": employee_name, "company_code": sheet_company_code}
                )

            date = ws.cell(row=row, column=settings.date_col).value
            shift = ws.cell(row=row, column=settings.shift_col).value
            overtime = ws.cell(row=row, column=settings.ovt_col).value
            overtime_hours = ws.cell(row=row, column=settings.ovt_hour_col).value
            # Check the whole report, not only the selected dates (warn only)
            self.check_overtime_row(ws, row, settings, f"{employee_id} {employee_name}".strip(), date_start_str, date_end_str)
                
            _id = ws.cell(row=row, column=settings.employee_id_col).value
            _name = ws.cell(row=row, column=settings.employee_name_col).value
            _notes = ws.cell(row=row, column=settings.notes_col).value
                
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

            if not (start_dt <= parsed_date <= end_dt):
                continue
                
            if not shift or not overtime or not overtime_hours:
                continue
                
            # Update persistent variables if current row has new values
            employee_id = str(_id).strip() if _id else employee_id
            employee_name = str(_name).strip() if _name else employee_name
            if _notes:
                notes = str(_notes).strip()
            elif not settings.empty_notes_use_the_row_above:
                notes = ""  # an empty Keterangan stays empty
                
            status, timein, timeout = self.map_status_by_shift(shift)
            
            key = f"{formatted_date}_{employee_id}"
            if key in self.overtime_index:
                self.overtime_index[key]["overtime"] += overtime
                self.add_note(self.overtime_index[key]["notes"], notes)  # the day's notes, joined
                continue
            
            self.overtime_index[key] = {
                "hris_overtime": 0,
                "date": formatted_date,
                "employee_id": employee_id,
                "employee_name": employee_name,
                "status": status,
                "overtime": overtime,
                "time_in": timein,
                "time_out": timeout,
                "notes": [notes] if notes else [],  # joined with "; " in the output
                "company_code": sheet_company_code
            }
                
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
                    matched_overtime_record["hris_overtime"] = float(overtime)
                elif employee_id_str in self.report_employees and float(overtime) != 0:
                    # No manual row that day: list it with Manual empty
                    employee = self.report_employees[employee_id_str]
                    self.hris_only[key] = {
                        "date": formatted_date,
                        "employee_id": employee_id_str,
                        "employee_name": employee["name"],
                        "company_code": employee["company_code"],
                        "hris_overtime": float(overtime),
                    }

    def _check_totals(
        self, hris_ws: list[Worksheet], settings: OvertimeSettings, hris: HrisSettings,
        date_start_str: str, date_end_str: str,
    ) -> None:
        """Warn about each employee whose total differs from HRIS, whatever dates are selected (warn only)."""
        totals = HrisTotals()
        for ws in hris_ws:
            read_hris_totals(ws, hris, date_start_str, totals)
        period = payroll_period(date_start_str, date_end_str)
        reason = why_not_checked(totals, period)
        if reason:
            logger.info("The HRIS totals weren't checked: %s.", reason, extra=log_parts("report"))
            return

        problems = check_totals(self.block_totals, totals, period, settings)
        for sheet in dict.fromkeys(b.sheet for b in self.block_totals):
            own = [(b, text) for b, text in problems if (b if isinstance(b, str) else b.sheet) == sheet]
            if own:  # the Log panel lists them under their own heading, not the HRIS sheet's
                logger.info("Totals that differ from HRIS, sheet: %s", sheet,
                            extra=log_parts("sheet", report="Totals against HRIS", sheet=sheet, company=""))
            for block, text in own:
                if isinstance(block, str):
                    logger.warning('Overtime report (sheet "%s"): %s', sheet, text, extra=log_parts("report"))
                    continue
                employee = f"{block.employee_id} {block.name}".strip()
                logger.warning('Overtime report (sheet "%s"), row %s, %s: %s', sheet, block.row, employee, text,
                               extra=log_parts("row", sheet=sheet, rows=f"Row {block.row}", id=block.employee_id,
                                               name=block.name, date="", text=text))

    def _print_overtime_index(self, overtime_index: dict[str, dict], targets: dict[str, Workbook]):
        # HRIS-only days go right after the same employee's rows. An employee with no
        # rows gets them after the nearest employee above them in the report that has rows.
        new_rows: dict[str | None, list[dict]] = {}
        has_rows = {r["employee_id"] for r in overtime_index.values()}
        for emp_id in self.report_employees:
            days = sorted((r for r in self.hris_only.values() if r["employee_id"] == emp_id), key=lambda r: r["date"])
            if not days:
                continue
            anchor = self._anchor_employee(emp_id, has_rows)
            new_rows.setdefault(anchor, []).extend(days)

        last_row_of = {r["employee_id"]: key for key, r in overtime_index.items()}

        for record in new_rows.pop(None, []):
            self._append_hris_only_row(record, targets)

        for key, record in overtime_index.items():
            target_ws = targets[record["company_code"]].active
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
                "; ".join(record["notes"]),
            ])
            if last_row_of.get(record["employee_id"]) == key:
                for new_record in new_rows.pop(record["employee_id"], []):
                    self._append_hris_only_row(new_record, targets)

    def _anchor_employee(self, emp_id: str, has_rows: set[str]) -> str | None:
        """The employee whose rows an HRIS-only day goes after (None = top of the file)."""
        if emp_id in has_rows:
            return emp_id
        company = self.report_employees[emp_id]["company_code"]
        order = list(self.report_employees)
        for prev in reversed(order[:order.index(emp_id)]):
            if prev in has_rows and self.report_employees[prev]["company_code"] == company:
                return prev
        return None

    def _append_hris_only_row(self, record: dict, targets: dict[str, Workbook]) -> None:
        """Manual empty, HRIS hours, Difference = 0 - HRIS; the other columns empty."""
        targets[record["company_code"]].active.append([
            None,
            record["hris_overtime"],
            0 - record["hris_overtime"],
            record["date"],
            record["employee_id"],
            record["employee_name"],
            None,
            None,
            None,
            None,
            None,
        ])
