from PySide6.QtWidgets import QCheckBox, QVBoxLayout

from model.helper.hris_templates import HRIS_ATTENDANCE
from ui.page.base_page import BasePage
from view_model.attendance_view_model import AttendanceViewModel
from view_model.template_view_model import TemplateViewModel


class AttendancePage(BasePage):
    template_type = "attendance"
    hris_template_type = HRIS_ATTENDANCE
    page_title = "Attendance"
    page_subtitle = "Split the attendance report by company, or compare it with HRIS."
    manual_label = "Attendance"
    hris_label = "HRIS Attendance"
    field_configs = {
        # Two per line: columns first, then rows
        "Employee ID Column": "e.g. 5",
        "Employee Name Column": "e.g. 6",
        "Company Code Column": "e.g. 7",
        "Row Counter Column": "e.g. 3",
        "Data Start Row": "e.g. 2",
        "Date Header Row": "e.g. 1",
    }
    text_configs = {
        "Sheet Names": "Enter sheet names separated by commas (e.g., Sheet1, Sheet2)",
        "Ignore List": "Enter Employee IDs to ignore, separated by commas (e.g., OBI-212365, OBI-756532)",
    }

    def __init__(self, template_vm: TemplateViewModel):
        self.attendance_vm = AttendanceViewModel()
        super().__init__(template_vm)

    def extract_job(self):
        return self.attendance_vm.extract_attendance

    def compare_job(self):
        return self.attendance_vm.compare_attendance

    def add_extra_fields(self, form: QVBoxLayout) -> None:
        self.checkbox_time_off_only = QCheckBox("Time Off Only")
        form.addWidget(self.checkbox_time_off_only)

    def extra_settings(self) -> dict:
        return {"time_off_only": self.checkbox_time_off_only.isChecked()}

    def load_extra_settings(self, settings: dict) -> None:
        self.checkbox_time_off_only.setChecked(settings["time_off_only"])

    def clear_extra_fields(self) -> None:
        self.checkbox_time_off_only.setChecked(False)
