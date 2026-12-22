from typing import Optional

from PySide6.QtWidgets import QCheckBox, QVBoxLayout

from model.data_class.settings import OVERTIME_OPTIONS
from model.helper.hris_templates import HRIS_OVERTIME
from ui.page.base_page import BasePage
from view_model.overtime_view_model import OvertimeViewModel
from view_model.template_view_model import TemplateViewModel


class OvertimePage(BasePage):
    template_type = "overtime"
    hris_template_type = HRIS_OVERTIME
    page_title = "Overtime"
    page_subtitle = "Split the overtime report by company, or compare it with HRIS. Every row is checked."
    manual_label = "Overtime"
    hris_label = "HRIS Overtime"
    field_configs = {
        # Two per line: columns first, then rows
        "Employee ID Column": "e.g. 5",
        "Row Counter Column": "e.g. 3",
        "Data Start Row": "e.g. 2",
    }
    text_configs = {
        "Sheet Names": "Enter sheet names separated by commas (e.g., Sheet1, Sheet2)",
    }

    def __init__(
        self,
        template_vm: Optional[TemplateViewModel] = None,
        overtime_vm: Optional[OvertimeViewModel] = None,
    ):
        self.overtime_vm = overtime_vm or OvertimeViewModel()
        super().__init__(template_vm or TemplateViewModel())

    def extract_job(self):
        return self.overtime_vm.extract_overtime

    def compare_job(self):
        return self.overtime_vm.compare_overtime

    # One checkbox per option, labelled with the key in words. A template without the
    # option, or no template, gets its default (how Cellmate worked before the option).

    def add_extra_fields(self, form: QVBoxLayout) -> None:
        self.option_checkboxes: dict[str, QCheckBox] = {}
        for key, default in OVERTIME_OPTIONS.items():
            box = QCheckBox(key.replace("_", " ").capitalize())
            box.setChecked(default)
            form.addWidget(box)
            self.option_checkboxes[key] = box

    def extra_settings(self) -> dict:
        return {key: box.isChecked() for key, box in self.option_checkboxes.items()}

    def load_extra_settings(self, settings: dict) -> None:
        for key, box in self.option_checkboxes.items():
            box.setChecked(bool(settings.get(key, OVERTIME_OPTIONS[key])))

    def clear_extra_fields(self) -> None:
        for key, box in self.option_checkboxes.items():
            box.setChecked(OVERTIME_OPTIONS[key])
