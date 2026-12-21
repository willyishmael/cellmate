from typing import Optional

from model.helper.hris_templates import HRIS_OVERTIME
from ui.page.base_page import BasePage
from view_model.overtime_optdrv_view_model import OvertimeOptDrvViewModel
from view_model.template_view_model import TemplateViewModel


class OvertimeOptDrvPage(BasePage):
    template_type = "overtime_optdrv"
    hris_template_type = HRIS_OVERTIME
    page_title = "OPTDRV Overtime"
    page_subtitle = "Split the OPTDRV Overtime report by company, or compare it with HRIS."
    manual_label = "OPTDRV Overtime"
    hris_label = "HRIS Overtime"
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
