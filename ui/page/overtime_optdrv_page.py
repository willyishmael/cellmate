from typing import Optional

from ui.page.base_page import BasePage
from view_model.overtime_optdrv_view_model import OvertimeOptDrvViewModel
from view_model.template_view_model import TemplateViewModel


class OvertimeOptDrvPage(BasePage):
    template_type = "overtime_optdrv"
    manual_label = "OPTDRV Overtime"
    hris_label = "HRIS Overtime"
    field_configs = {
        "Employee ID Column": "Enter Employee ID Column Index (e.g., 5)",
        "Employee Name Column": "Enter Employee Name Column Index (e.g., 6)",
        "Company Code Column": "Enter Company Code Column Index (e.g., 7)",
        "Data Start Row": "Enter Data Start Row Index (e.g., 2)",
        "Date Header Row": "Enter Date Header Row Index (e.g., 1)",
        "Row Counter Column": "Enter Row Counter Column Index (e.g., 3)",
    }
    text_configs = {
        "Sheet Names": "Enter sheet names separated by commas (e.g., Sheet1, Sheet2)",
    }

    def __init__(
        self,
        template_vm: Optional[TemplateViewModel] = None,
        overtime_vm: Optional[OvertimeOptDrvViewModel] = None,
    ):
        self.overtime_vm = overtime_vm or OvertimeOptDrvViewModel()
        super().__init__(template_vm or TemplateViewModel())

    def extract_job(self):
        return self.overtime_vm.extract_overtime

    def compare_job(self):
        return self.overtime_vm.compare_overtime
