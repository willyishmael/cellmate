from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QMessageBox, QPushButton, QSplitter, QVBoxLayout, QWidget,
)

from model.helper.hris_templates import HRIS_OVERTIME, HRIS_TEMPLATE_NAME
from ui.page.base_page import BasePage
from ui.widget.card import PAGE_MARGINS, Card, apply_card_style, page_header
from ui.widget.file_slot import FileSlot
from ui.widget.form_field_group import field_label
from ui.widget.loading_dialog import LoadingDialog
from ui.widget.log_panel import LogPanel
from ui.widget.output_folder import choose_output_dir
from ui.widget.period_date_widget import PeriodDateWidget
from ui.widget.settings_form_style import FIELD_HEIGHT, apply_settings_form_style
from ui.widget.worker import Worker
from view_model.department_check_view_model import DepartmentCheckViewModel
from view_model.template_view_model import TemplateViewModel

NO_TEMPLATE = "Select Template"


class DepartmentCheckPage(QWidget):
    """Check a department's attendance, overtime and OPTDRV Overtime reports against HRIS Overtime.

    Left: the page title, a Files card with four file slots, and the Check Department
    button. Right: a Settings card with a template for each report (existing templates,
    nothing saved here) and the period. Bottom: a Log card.
    """

    # (label, template type) for each report's template dropdown
    REPORTS = {
        "attendance": ("Attendance Template", "attendance"),
        "overtime": ("Overtime Template", "overtime"),
        "optdrv": ("OPTDRV Overtime Template", "overtime_optdrv"),
    }

    def __init__(
        self,
        template_vm: Optional[TemplateViewModel] = None,
        check_vm: Optional[DepartmentCheckViewModel] = None,
    ):
        super().__init__()
        self.template_vm = template_vm or TemplateViewModel()
        self.check_vm = check_vm or DepartmentCheckViewModel()
        self.dropdowns: dict[str, QComboBox] = {}

        apply_card_style(self)
        top_layout = QHBoxLayout()
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(16)
        top_layout.addLayout(self._build_left_panel(), 1)
        top_layout.addWidget(self._build_right_panel(), 1)
        top = QWidget()
        top.setLayout(top_layout)

        self.log_panel = LogPanel("Logs from Check Department show here.")
        log_card = Card()
        log_card.body.addWidget(self.log_panel)
        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(top)
        splitter.addWidget(log_card)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(16)  # the same gap above the log as between the two panes
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setSizes([10_000, 170])

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(*PAGE_MARGINS)
        main_layout.addWidget(splitter)

        self.template_vm.templates_changed.connect(self.load_templates_to_dropdowns)
        self.load_templates_to_dropdowns()

    # --- layout -----------------------------------------------------------------------

    def _build_left_panel(self) -> QVBoxLayout:
        left_panel = QVBoxLayout()
        left_panel.setSpacing(14)
        header, _ = page_header("Department Check", "Find HRIS overtime missing from the reports.")
        left_panel.addLayout(header)

        self.attendance_slot = FileSlot("Attendance")
        self.overtime_slot = FileSlot("Overtime", note="optional")
        self.optdrv_slot = FileSlot("OPTDRV Overtime", note="optional")
        self.hris_slot = FileSlot("HRIS Overtime")
        files = Card("Files", "Drop a file on a box, or click it to browse.")
        for slot in (self.attendance_slot, self.overtime_slot, self.optdrv_slot, self.hris_slot):
            files.body.addWidget(slot)

        # The Files card scrolls when the window is short; the button below stays in place
        files_widget = QWidget()
        files_box = QVBoxLayout(files_widget)
        files_box.setContentsMargins(0, 0, 0, 0)
        files_box.addWidget(files)
        files_box.addStretch(1)
        left_panel.addWidget(BasePage._scroll_area(files_widget), 1)

        self.btn_check = QPushButton("🔍 Check Department")
        self.btn_check.setObjectName("Primary")
        self.btn_check.setFixedHeight(42)
        self.btn_check.clicked.connect(self.on_check)
        left_panel.addWidget(self.btn_check)
        return left_panel

    def _build_right_panel(self) -> QWidget:
        right_widget = QWidget()
        right_panel = QVBoxLayout(right_widget)
        right_panel.setContentsMargins(0, 0, 0, 0)

        form = QVBoxLayout()
        form.setSpacing(2)
        for key, (label, _) in self.REPORTS.items():
            dropdown = QComboBox()
            dropdown.setFixedHeight(FIELD_HEIGHT)
            self.dropdowns[key] = dropdown
            form.addWidget(field_label(label))
            form.addWidget(dropdown)
            form.addSpacing(8)
        self.period_date_widget = PeriodDateWidget()
        form.addWidget(self.period_date_widget)

        form_widget = QWidget()
        form_box = QVBoxLayout(form_widget)
        form_box.setContentsMargins(0, 0, 14, 0)  # room for the scroll bar
        form_box.addLayout(form)
        form_box.addStretch(1)
        right_panel.addWidget(BasePage._scroll_area(form_widget), 1)
        apply_settings_form_style(right_widget)
        card = Card("Settings")
        card.body.addWidget(right_widget, 1)
        return card

    # --- templates --------------------------------------------------------------------

    def load_templates_to_dropdowns(self) -> None:
        """Fill each dropdown with that report's templates, keeping the current choice if it still exists."""
        for key, (_, template_type) in self.REPORTS.items():
            dropdown = self.dropdowns[key]
            current = dropdown.currentText()
            dropdown.blockSignals(True)
            dropdown.clear()
            dropdown.addItem(NO_TEMPLATE)
            for t in self.template_vm.get_templates(template_type=template_type):
                dropdown.addItem(t.name)
            index = dropdown.findText(current)
            dropdown.setCurrentIndex(index if index > 0 else 0)
            dropdown.blockSignals(False)

    def _template_settings(self, key: str) -> dict | None:
        """The chosen template's settings for a report, or None when none is chosen."""
        dropdown = self.dropdowns[key]
        if dropdown.currentIndex() <= 0:
            return None
        name = dropdown.currentText()
        template_type = self.REPORTS[key][1]
        for t in self.template_vm.get_templates(template_type=template_type):
            if t.name == name:
                return dict(t.settings, template_name=t.name)
        return None

    def _hris_settings(self) -> dict | None:
        for t in self.template_vm.get_templates(template_type=HRIS_OVERTIME):
            if t.name == HRIS_TEMPLATE_NAME:
                return dict(t.settings)
        return None

    # --- check ------------------------------------------------------------------------

    def _collect(self) -> tuple | None:
        """Everything the check needs, or None after showing what is missing."""
        def stop(message: str):
            QMessageBox.warning(self, "Warning", message)
            return None

        for slot in (self.attendance_slot, self.hris_slot):
            ok, message = slot.validate_file()
            if not ok:
                return stop(message)
        overtime_file = self.overtime_slot.file_path
        optdrv_file = self.optdrv_slot.file_path
        if not overtime_file and not optdrv_file:
            return stop("Please add the Overtime file, the OPTDRV Overtime file, or both.")

        settings = {}
        needed = {"attendance": True, "overtime": bool(overtime_file), "optdrv": bool(optdrv_file)}
        for key, (label, _) in self.REPORTS.items():
            settings[key] = self._template_settings(key) if needed[key] else None
            if needed[key] and settings[key] is None:
                return stop(f"Please choose the {label}.")

        hris_settings = self._hris_settings()
        if hris_settings is None:
            return stop(f"The {HRIS_TEMPLATE_NAME} template ({HRIS_OVERTIME}) is missing. "
                        "Restart Cellmate to add it again.")

        start = self.period_date_widget.start_date_picker.date().toString("yyyy-MM-dd")
        end = self.period_date_widget.end_date_picker.date().toString("yyyy-MM-dd")
        return (
            settings["attendance"], settings["overtime"], settings["optdrv"], start, end,
            self.attendance_slot.file_path, overtime_file, optdrv_file, self.hris_slot.file_path,
            hris_settings,
        )

    def on_check(self) -> None:
        args = self._collect()
        if args is None:
            return
        ok, output_dir = choose_output_dir(self, self.attendance_slot.file_path)
        if not ok:
            return
        start, end, files = args[3], args[4], [f for f in args[5:9] if f]
        period = start if start == end else f"{start} to {end}"
        details = " · ".join([Path(f).name for f in files] + [period])
        args = (*args, output_dir)
        self.worker = Worker(self.check_vm.check_department, *args)
        self.loading_dialog = LoadingDialog("Checking the department...", self.worker, self)
        self.log_panel.start_run(self.worker, "Department Check", details)
        self.worker.finished.connect(self._on_finished)
        self.worker.error.connect(self._on_error)
        self.worker.cancelled.connect(self.loading_dialog.finish)
        self.worker.start()
        self.loading_dialog.show()

    def _on_finished(self, result) -> None:
        self.loading_dialog.finish()
        if result.success:
            QMessageBox.information(self, "Success", "Department check completed successfully.")
        else:
            QMessageBox.warning(self, "Warning", f"Department check failed:\n\n{result.message}")

    def _on_error(self, error_msg: str) -> None:
        self.loading_dialog.finish()
        QMessageBox.critical(self, "Error", f"An error occurred during the department check: {error_msg}")
