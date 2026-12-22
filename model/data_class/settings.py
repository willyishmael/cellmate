from dataclasses import dataclass

# Overtime template options (Overtime tab checkboxes): settings key -> the value for a
# template without the key, which is how Cellmate worked before the option existed.
# The checkbox label is the key in words: "Empty notes use the row above".
OVERTIME_OPTIONS = {
    "empty_notes_use_the_row_above": True,
    "check_hours_against_start_and_finish": True,
    "check_overtime_against_shift_hours": True,
}

@dataclass
class AttendanceSettings:
    """Settings for attendance processing."""
    employee_id_col: int
    employee_name_col: int
    company_code_col: int
    data_start_row: int
    date_header_row: int
    row_counter_col: int
    sheet_names: list[str]
    ignore_list: list[str]
    company_codes: dict
    time_off_only: bool
    
@dataclass
class OvertimeSettings:
    """Settings for overtime processing."""
    employee_id_col: int
    data_start_row: int
    row_counter_col: int
    sheet_names: list[str]
    company_codes: dict
    employee_name_col: int
    date_col: int
    shift_col: int
    ovt_start_col: int
    ovt_end_col: int
    ovt_hour_col: int
    ovt_col: int
    notes_col: int
    # The options in OVERTIME_OPTIONS
    empty_notes_use_the_row_above: bool = True  # else an empty Keterangan stays empty
    check_hours_against_start_and_finish: bool = True  # the overtime check: start to finish = hours (J)
    check_overtime_against_shift_hours: bool = True  # the overtime check: overtime outside the shift
    
@dataclass
class HrisSettings:
    """The HRIS export layout, from the "HRIS" template of the compare's type."""
    employee_id_col: int
    date_header_row: int
    data_start_row: int
    first_date_col: int

@dataclass
class OvertimeOptDrvSettings:
    """Settings for overtime optdrv processing."""
    employee_id_col: int
    data_start_row: int
    date_header_row: int
    employee_name_col: int
    row_counter_col: int
    sheet_names: list[str]
    company_code_col: int
    company_codes: dict