import logging
from datetime import date, timedelta
from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from model.data_class.settings import (
    OVERTIME_OPTIONS, AttendanceSettings, HrisSettings, OvertimeOptDrvSettings, OvertimeSettings,
)
from model.helper.date_utils import format_date, try_parse_date
from model.helper.cancel import check_cancelled
from model.helper.log_parts import parts as log_parts
from model.helper.overtime_row_check import SHIFTS, check_overtime_row, payroll_period, shift_key

logger = logging.getLogger(__name__)

# What Extract and Compare do with an employee's two rows in one sheet, for check_repeated_rows
ATTENDANCE_TWICE = "Extract copies both; Compare uses the first on a day both fill."
OPTDRV_TWICE = "Extract copies both; Compare adds their hours on the same day."

class BaseProcessor:
    
    def apply_attendance_settings(self, settings: dict[str, any]) -> AttendanceSettings:
        """
        Apply or update settings before running processing.
        Should be called every time before extract/compare.
        Returns an AttendanceSettings object with parsed configuration.
        """

        self.attendance_settings = AttendanceSettings(
            employee_id_col=int(settings.get("employee_id_column") or 2),
            employee_name_col=int(settings.get("employee_name_column") or 3),
            company_code_col=int(settings.get("company_code_column") or 5),
            data_start_row=int(settings.get("data_start_row") or 5),
            date_header_row=int(settings.get("date_header_row") or 4),
            row_counter_col=int(settings.get("row_counter_column") or 1),
            sheet_names=self._parse_comma_list(settings.get("sheet_names", "")),
            ignore_list=self._parse_comma_list(settings.get("ignore_list", "")),
            company_codes=settings.get("company_codes", {}),
            time_off_only=settings.get("time_off_only", False)
        )

        return self.attendance_settings
    
    def apply_overtime_settings(self, settings: dict[str, any]) -> OvertimeSettings:
        """
        Apply or update settings before running processing.
        Should be called every time before extract/compare.
        Returns an OvertimeSettings object with parsed configuration.
        """

        # parse primary columns and derive related column indices
        emp_col = int(settings.get("employee_id_column") or 2)
        data_start = int(settings.get("data_start_row") or 5)
        row_counter = int(settings.get("row_counter_column") or 1)

        name_col = emp_col + 1
        date_col = name_col + 2
        shift_col = date_col + 1
        ovt_start_col = shift_col + 1
        ovt_end_col = ovt_start_col + 1
        ovt_hour_col = ovt_end_col + 1
        ovt_col = ovt_hour_col + 1
        notes_col = ovt_col + 2

        self.overtime_settings = OvertimeSettings(
            employee_id_col=emp_col,
            data_start_row=data_start,
            row_counter_col=row_counter,
            sheet_names=self._parse_comma_list(settings.get("sheet_names", "")),
            company_codes=settings.get("company_codes", {}),
            employee_name_col=name_col,
            date_col=date_col,
            shift_col=shift_col,
            ovt_start_col=ovt_start_col,
            ovt_end_col=ovt_end_col,
            ovt_hour_col=ovt_hour_col,
            ovt_col=ovt_col,
            notes_col=notes_col,
            **{key: settings.get(key, default) for key, default in OVERTIME_OPTIONS.items()},
        )

        return self.overtime_settings
    
    def apply_overtime_optdrv_settings(self, settings: dict[str, any]) -> OvertimeOptDrvSettings:
        """
        Apply or update settings before running processing.
        Should be called every time before extract/compare.
        Returns an OvertimeOptDrvSettings object with parsed configuration.
        """

        self.overtime_optdrv_settings = OvertimeOptDrvSettings(
            employee_id_col=int(settings.get("employee_id_column") or 2),
            data_start_row=int(settings.get("data_start_row") or 5),
            employee_name_col=int(settings.get("employee_name_column") or 3),
            date_header_row=int(settings.get("date_header_row") or 4),
            row_counter_col=int(settings.get("row_counter_column") or 1),
            company_code_col=int(settings.get("company_code_column") or 5),
            sheet_names=self._parse_comma_list(settings.get("sheet_names", "")),
            company_codes=settings.get("company_codes", {})
        )

        return self.overtime_optdrv_settings
    
    def apply_hris_settings(self, settings: dict[str, any], template_type: str) -> HrisSettings:
        """Read the HRIS layout from an "HRIS" template's settings.

        Unlike the manual report settings there are no fallback values: an empty
        or non-number value stops the compare, naming the template and the field.
        """

        def number(key: str, label: str) -> int:
            value = str(settings.get(key, "")).strip()
            if not value.isdigit() or int(value) < 1:
                raise ValueError(
                    f"The HRIS template ({template_type}) needs a number of 1 or more "
                    f"for '{label}'. Fix it in the Templates tab."
                )
            return int(value)

        return HrisSettings(
            employee_id_col=number("employee_id_column", "Employee ID Column"),
            date_header_row=number("date_header_row", "Date Header Row"),
            data_start_row=number("data_start_row", "Data Start Row"),
            first_date_col=number("first_date_column", "First Date Column"),
        )

    def load_source_wb(self, file_path: str) -> Workbook:
        """Load Source Excel file. This will handle both attendance and overtime files."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        check_cancelled()
        source_wb = load_workbook(path, data_only=True)
        check_cancelled()
        return source_wb
    
    def load_hris_wb(self, hris_file: str) -> Workbook:
        """Load HRIS Excel file. This will handle both attendance and overtime HRIS files."""
        path = Path(hris_file)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        check_cancelled()
        hris_wb = load_workbook(path, data_only=True)
        check_cancelled()
        return hris_wb

    def get_output_dir(self, file_path: str, output_dir: str | None = None) -> Path:
        """Where output files are saved: the chosen folder, or next to the report when none is given."""
        return Path(output_dir) if output_dir else Path(file_path).parent

    def get_source_sheets(self, source_wb: Workbook, sheet_names: list[str], report: str) -> list[Worksheet]:
        """Return sheet objects based on settings.sheet_names.

        Names that aren't in the workbook are warned about. Raises ValueError, so nothing is
        saved, when none of them is. report names the file in both: "Overtime report".
        """
        if not source_wb:
            raise ValueError("Workbook not loaded yet.")
        if not sheet_names:
            return [source_wb.active]

        def quoted(names: list[str]) -> str:  # quotes show a stray space
            return ", ".join(f'"{name}"' for name in names)

        missing = [name for name in sheet_names if name not in source_wb.sheetnames]
        if len(missing) == len(sheet_names):
            raise ValueError(
                f"The {report} has none of the sheets in Sheet Names.\n\n"
                f"Sheet Names: {quoted(sheet_names)}\n"
                f"Sheets in the file: {quoted(source_wb.sheetnames)}\n\n"
                "Check the file and the template's Sheet Names, then try again."
            )
        if missing:
            one = len(missing) == 1
            logger.warning(
                "%s: %s %s from Sheet Names %s in the workbook. Its sheets: %s.",
                report, "sheet" if one else "sheets", quoted(missing), "isn't" if one else "aren't",
                quoted(source_wb.sheetnames), extra=log_parts("report"),
            )
        return [source_wb[sheet] for sheet in sheet_names if sheet in source_wb.sheetnames]
    
    def warn_ticked_companies_without_sheet(self, sheets: list[Worksheet], ticked) -> None:
        """Overtime report: warn about each ticked company that none of the sheets read is for.

        The company comes from the sheet name (see _company_code_from_sheet_title).
        """
        found = {self._company_code_from_sheet_title(ws.title) for ws in sheets}
        names = ", ".join(ws.title for ws in sheets)
        for code in ticked:
            if code in found:
                continue
            logger.warning("Overtime report: %s is ticked, but none of the sheets read (%s) is a %s sheet. "
                           "The company comes from the sheet name.", code, names, code, extra=log_parts("report"))

    def get_hris_source_sheets(self, hris_wb: Workbook) -> list[Worksheet]:
        """Return sheet objects based on settings.sheet_names."""
        if not hris_wb: 
            raise ValueError("Workbook not loaded yet.")
        return [hris_wb[sheet] for sheet in hris_wb.sheetnames]
    
    def map_status_by_code(self, code: str) -> tuple[str, str, str]:
        """Map attendance codes to descriptions and time ranges."""
        code = str(code).strip().upper()
        mapping = {
            "H":  ("Hadir (H)", "07:00", "18:00"),
            "HM": ("Hadir shift malam (HM)", "19:00", "06:00"),
            "A":  ("Alpa (A)", "", ""),
            "S":  ("Sakit (S)", "", ""),
            "I":  ("Izin (I)", "", ""),
            "HC": ("Cuti (C)", "", ""),
            "DLK":("Dinas Luar Kota (DLK)", "", ""),
            "OFF":("OFF", "", ""),
        }
        return mapping.get(code, ("", "", ""))
    
    def map_status_by_shift(self, shift: str) -> tuple[str, str, str]:
        """Map shift to descriptions and time ranges."""
        code = shift_key(shift)
        return SHIFTS.get(code, (code, "", ""))
    
    def find_period_columns(
        self,
        ws: Worksheet,
        report: str,
        header_dates: list[tuple[int, str]],
        header_row: int,
        date_start_str: str,
        date_end_str: str,
    ) -> tuple[int, int]:
        """Return the columns of the period's start and end dates in a report sheet.

        report names the file for the error message ("manual report" or "HRIS export").
        header_dates is a list of (column, "YYYY-MM-DD"). Raises ValueError when
        either date is missing, so nothing is processed or saved.
        """
        start_col = next((col for col, date in header_dates if date == date_start_str), None)
        end_col = next((col for col, date in reversed(header_dates) if date == date_end_str), None)

        missing = [d for d, col in ((date_start_str, start_col), (date_end_str, end_col)) if col is None]
        if missing:
            raise ValueError(
                f'The {report} (sheet "{ws.title}") has no column for {" and ".join(missing)} '
                f"in its date row (row {header_row}).\n\n"
                "Check that the selected period is right, or fix the dates in that "
                "file, then try again."
            )
        return start_col, end_col

    def find_overtime_blocks(
        self,
        ws: Worksheet,
        settings: OvertimeSettings,
        last_data_row: int,
    ) -> dict[int, tuple[str, str]]:
        """Return {first row of each employee block: (employee ID, employee name)}.

        In the overtime report each employee is a block of rows, with the ID and
        name typed in the block's first row. Any row with an ID starts a new block;
        rows without an ID belong to the block above. The NO column and merged cells
        are not used: the report is edited by hand, and both are often incomplete.
        Raises ValueError, so nothing is saved, when the first data row has no ID
        (the report or the template's Data Start Row / Employee ID Column is wrong),
        or when a row has a new employee name but no ID.
        """
        id_letter = get_column_letter(settings.employee_id_col)
        rows = range(settings.data_start_row, last_data_row + 1)
        first_id = self._text(ws.cell(row=settings.data_start_row, column=settings.employee_id_col).value)
        has_data = any(
            self._text(ws.cell(row=r, column=col).value)
            for r in rows
            for col in (settings.employee_id_col, settings.date_col)
        )
        if not first_id and has_data:
            raise ValueError(
                f'The overtime report (sheet "{ws.title}") has no ID in its first data row '
                f"(row {settings.data_start_row}, column {id_letter}).\n\n"
                "Fill in the ID in the report, or check the template's Data Start Row "
                "and Employee ID Column, then try again."
            )

        blocks = {}
        current_name = None
        for row in range(settings.data_start_row, last_data_row + 1):
            emp_id = self._text(ws.cell(row=row, column=settings.employee_id_col).value)
            name = self._text(ws.cell(row=row, column=settings.employee_name_col).value)
            if emp_id:
                blocks[row] = (emp_id, name)
                current_name = name
            elif name and name != current_name:
                raise ValueError(
                    f'The overtime report (sheet "{ws.title}") has {name} in row {row} '
                    f"but no ID in column {id_letter}.\n\n"
                    "Fill in the ID in the report, or check the template's "
                    "Employee ID Column, then try again."
                )
        return blocks

    def check_repeated_employees(
        self, ws: Worksheet, blocks: dict[int, tuple[str, str]], seen: list[tuple[str, int, str, str]],
        report: str = "Overtime report", unit: str = "block",
        twice_text: str = "Their hours on the same day are added together.",
    ) -> None:
        """Warn about blocks (or rows) that repeat an employee, or share an ID or a name (warn only).

        blocks: this sheet's {first row: (ID, name)}. seen: (sheet, row, ID, name) of the blocks
        read so far in this run, from this and earlier sheets; this sheet's blocks are added.
        - Inside one sheet, the same employee twice is warned, with twice_text saying what
          happens to them. It is usually a copy-paste mistake.
        - The same employee in two sheets is expected, so not warned.
        - The same ID with a different name, or the same name with a different ID, is warned
          inside a sheet and across sheets.
        Each block is warned against the first earlier block it matches, so each pair once.
        report and unit name them in the warning: "Overtime report" and its blocks, or the
        Attendance and OPTDRV reports' rows (see check_repeated_rows).
        """
        def norm(name: str) -> str:
            return " ".join(name.split()).upper()

        def show(name: str) -> str:
            return name or "(no name)"

        for row, (emp_id, name) in sorted(blocks.items()):
            twice = same_id = same_name = None
            for other in seen:
                o_sheet, o_row, o_id, o_name = other
                ids_match, names_match = o_id == emp_id, norm(o_name) == norm(name)
                if ids_match and names_match:
                    if o_sheet == ws.title and twice is None:
                        twice = other
                elif ids_match and same_id is None:
                    same_id = other
                elif names_match and name and same_name is None:  # two blocks with no name aren't a match
                    same_name = other

            def warn(earlier, who: str, emp: str, person: str, text: str) -> None:
                where = self._block_pair(report, ws.title, earlier, row)
                logger.warning(f"{where}: {who} {text}",
                               extra=self._pair_parts(ws.title, earlier, row, emp, person, text, unit))

            if twice:
                warn(twice, f"{emp_id} {name}", emp_id, name, f"has two {unit}s. {twice_text}")
            if same_id:
                warn(same_id, emp_id, emp_id, "", f"is {show(same_id[3])} in one and {show(name)} in the other.")
            if same_name:
                warn(same_name, name, "", name, f"has ID {same_name[2]} in one and {emp_id} in the other.")
            seen.append((ws.title, row, emp_id, name))

    def check_repeated_rows(
        self, ws: Worksheet, first_row: int, last_row: int, id_col: int, name_col: int,
        seen: list[tuple[str, int, str, str]], report: str, twice_text: str, ignore_list: list[str] = (),
    ) -> None:
        """A one-row-per-employee report (Attendance, OPTDRV): check_repeated_employees on its rows.

        Rows without an ID, and IDs on the ignore list, are left out, as Extract and Compare leave them out.
        """
        rows = {}
        for row in range(first_row, last_row + 1):
            raw_id = ws.cell(row=row, column=id_col).value
            emp_id = self._text(raw_id) if raw_id else ""
            if emp_id and emp_id not in ignore_list:
                rows[row] = (emp_id, self._text(ws.cell(row=row, column=name_col).value))
        self.check_repeated_employees(ws, rows, seen, report=report, unit="row", twice_text=twice_text)

    @staticmethod
    def _block_pair(report: str, sheet: str, earlier: tuple[str, int, str, str], row: int) -> str:
        """Where two blocks are: 'Overtime report (sheet "TMP"), rows 9 and 40', or both sheets."""
        if earlier[0] == sheet:
            return f'{report} (sheet "{sheet}"), rows {earlier[1]} and {row}'
        return f'{report}, sheet "{earlier[0]}" row {earlier[1]} and sheet "{sheet}" row {row}'

    @staticmethod
    def _pair_parts(
        sheet: str, earlier: tuple[str, int, str, str], row: int, emp_id: str, name: str, text: str, unit: str,
    ) -> dict:
        """The Log panel's parts for a repeated-employee warning, listed under this sheet."""
        if earlier[0] == sheet:
            rows = f"Rows {earlier[1]}, {row}"
        else:
            rows = f"Row {row}"
            text = f'{text} (The other {unit} is in sheet "{earlier[0]}", row {earlier[1]}.)'
        return log_parts("row", sheet=sheet, rows=rows, id=emp_id, name=name, date="", text=text)

    @staticmethod
    def add_note(notes: list[str], note: str) -> None:
        """Add an overtime row's Keterangan to its day's notes: in report order, each once, empties left out.

        The output's Keterangan is the notes joined with "; ".
        """
        if note and note not in notes:
            notes.append(note)

    def check_overtime_row(
        self, ws: Worksheet, row: int, settings: OvertimeSettings, employee: str,
        date_start_str: str, date_end_str: str,
    ) -> None:
        """Warn about a filled-in overtime row whose date, hours or total is wrong (warn only).

        Every row of the report is checked, whatever dates are selected: the date
        against the payroll period (26th to 25th), the hours against the start and
        finish times, the total against the hours times the multiplier, and the
        overtime against the shift's hours. The template's options can turn off the
        start-and-finish and the shift-hours checks.
        """
        period = payroll_period(date_start_str, date_end_str)
        for message, fields in check_overtime_row(ws, row, settings, employee, date_start_str, period):
            logger.warning(message, extra=log_parts("row", **fields))

    def warn_header_dates(self, ws: Worksheet, header_row: int, first_col: int, date_start_str: str) -> None:
        """Log a warning for each cell in a report's date row that isn't a date or doesn't follow on.

        Only the cells between the first and last date are checked, so labels or
        totals before or after the dates are left alone. Warn only; nothing stops.
        """
        cells = []
        for col in range(first_col, ws.max_column + 1):
            value = ws.cell(row=header_row, column=col).value
            parsed = None if value is None else try_parse_date(format_date(value, date_start_str))
            cells.append((col, value, parsed))
        dated = [i for i, (_, _, d) in enumerate(cells) if d is not None]
        if not dated:
            return
        span = cells[dated[0]:dated[-1] + 1]

        def where(col):
            return f'Manual report (sheet "{ws.title}"), date row {header_row}, cell {get_column_letter(col)}{header_row}'

        def cell_parts(col, text):
            return log_parts("row", sheet=ws.title, rows=f"Cell {get_column_letter(col)}{header_row}",
                             id="", name="", date="", text=f"date row: {text}")

        # Each column is the next day. A cell that isn't a date still takes its day's place.
        expected = None
        for i, (col, value, d) in enumerate(span):
            if d is None:
                shown = "(empty)" if value is None or str(value).strip() == "" else f'"{value}"'
                text = f"{shown} is not a date"
                logger.warning("%s: %s", where(col), text, extra=cell_parts(col, text))
            elif expected is not None and d != expected:
                text = f"{d.isoformat()} is not the next day (expected {expected.isoformat()})"
                logger.warning("%s: %s", where(col), text, extra=cell_parts(col, text))
                # One wrong cell when the next cell carries on as expected: keep counting from
                # the expected date, so only this cell is reported. Otherwise count on from here.
                nxt = span[i + 1][2] if i + 1 < len(span) else None
                if nxt != expected + timedelta(days=1):
                    expected = d
            elif expected is None:
                expected = d
            expected = expected + timedelta(days=1) if expected is not None else None

    def count_employees(
        self, ws: Worksheet, first_row: int, last_row: int, id_col: int, ignore_list: list[str] = (),
    ) -> tuple[int, int]:
        """(rows with an employee ID, of those the ones on the ignore list), for a one-row-per-employee sheet."""
        employees = ignored = 0
        for row in range(first_row, last_row + 1):
            emp_id = ws.cell(row=row, column=id_col).value
            if emp_id is None or str(emp_id).strip() == "":
                continue
            if str(emp_id).strip() in ignore_list:
                ignored += 1
            else:
                employees += 1
        return employees, ignored

    def log_rows_read(
        self, ws: Worksheet, first_row: int, last_row: int, employees: int,
        ignored: int = 0, columns: tuple[int, int] | None = None, unit: str = "employee",
    ) -> None:
        """Log the rows read from a report sheet, so the template's rows can be checked against it.

        e.g. 'Sheet "MSC": data rows 5 to 30 (26 rows), 24 employees, columns 7 to 36'

        unit: what employees counts, e.g. "employee block" in the overtime report, where a repeated employee
        counts twice.
        """
        rows = last_row - first_row + 1
        count = f"{rows} row{'' if rows == 1 else 's'}"
        people = f"{employees} {unit}{'' if employees == 1 else 's'}"
        if ignored:
            people = f"{people}, {ignored} ignored"
        cols = [f"columns {columns[0]} to {columns[1]}"] if columns else []
        message = ", ".join([f'Sheet "{ws.title}": data rows {first_row} to {last_row} ({count})', people, *cols])
        panel = " · ".join([f"{first_row} to {last_row}", count, people, *cols])  # "5 to 22 · 18 rows · ..."
        logger.info(message, extra=log_parts("rows", text=panel))

    def log_hris_rows_read(self, ws: Worksheet, hris: HrisSettings, columns: tuple[int, int]) -> None:
        """Log the rows read from an HRIS export sheet, as for a report: from the first data row to the sheet's end."""
        employees, _ = self.count_employees(ws, hris.data_start_row, ws.max_row, hris.employee_id_col)
        self.log_rows_read(ws, hris.data_start_row, ws.max_row, employees, columns=columns)

    def check_employee_name(self, ws: Worksheet, row: int, name_col: int, name) -> None:
        """Raise ValueError when a report row has an employee ID but no name."""
        if name is None or str(name).strip() == "":
            raise ValueError(
                f'The manual report (sheet "{ws.title}") has an ID with no name in row {row} '
                f"(column {get_column_letter(name_col)}).\n\n"
                "Fill in the name, then try again."
            )

    def _text(self, value) -> str:
        """A cell value as trimmed text; empty cells give ""."""
        return "" if value is None else str(value).strip()

    def _parse_comma_list(self, value: str) -> list[str]:
        """Convert comma-separated text into a list of trimmed strings."""
        if not value:
            return []
        return [x.strip() for x in value.split(",") if x.strip()]
    
    def _company_code_from_sheet_title(self, title: str) -> str | None:
        """Determine company code from a worksheet title."""
        if not title:
            return None
        t = str(title).upper()
        for code in ("PTM", "TMP", "PM"):
            if code in t:
                return code
        return None