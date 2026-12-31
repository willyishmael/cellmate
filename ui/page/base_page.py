from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QInputDialog, QMessageBox,
    QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget,
)

from model.helper.hris_templates import HRIS_TEMPLATE_NAME
from model.template_model import Template
from ui.widget.card import PAGE_MARGINS, Card, apply_card_style, page_header
from ui.widget.company_code_checkbox import CompanyCodeCheckbox
from ui.widget.file_slot import FileSlot
from ui.widget.form_field_group import FormFieldGroup, field_label
from ui.widget.loading_dialog import LoadingDialog
from ui.widget.log_panel import LogPanel
from ui.widget.multi_text_field_group import MultiTextFieldGroup
from ui.widget.output_folder import choose_output_dir
from ui.widget.period_date_widget import PeriodDateWidget
from ui.widget.settings_form_style import apply_settings_form_style
from ui.widget.template_bar import TemplateBar
from ui.widget.worker import Worker
from view_model.template_view_model import TemplateViewModel


class BasePage(QWidget):
    """The layout and behaviour shared by the Attendance, Overtime and OPTDRV Overtime pages.

    Left: the page title, a Files card with a slot for the manual report and one for
    the HRIS export, then the Extract and Compare buttons. Right: a Settings card with
    the template bar, the dates, company codes and the settings fields. Bottom: a Log
    card for this page's runs.

    A page sets the class attributes below and implements extract_job() and
    compare_job(). Pages with extra fields override the add_*/extra_* hooks.
    """

    template_type: str = ""
    hris_template_type: str = ""  # whose "HRIS" template Compare reads
    page_title: str = ""     # e.g. "Attendance"
    page_subtitle: str = ""  # one line on what the page does
    manual_label: str = ""  # e.g. "Attendance"
    hris_label: str = ""    # e.g. "HRIS Attendance"
    field_configs: dict[str, str] = {}  # number fields: label -> placeholder
    text_configs: dict[str, str] = {}   # comma-separated text fields: label -> placeholder

    def __init__(self, template_vm: TemplateViewModel):
        super().__init__()
        self.template_vm = template_vm
        self.current_template_index: int | None = None
        self.templates: list[Template] = []

        apply_card_style(self)
        top_layout = QHBoxLayout()
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(16)
        top_layout.addLayout(self._build_left_panel(), 1)
        top_layout.addWidget(self._build_right_panel(), 1)
        top = QWidget()
        top.setLayout(top_layout)

        # Drag the line between the form and the log to resize them
        self.log_panel = LogPanel()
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

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(*PAGE_MARGINS)
        main_layout.addWidget(splitter)
        self.setLayout(main_layout)

        self.template_vm.templates_changed.connect(self.load_templates_to_dropdown)
        self.load_templates_to_dropdown()

    # --- what each page provides ------------------------------------------------------

    def extract_job(self) -> Callable:
        """The view model function that runs Extract: f(settings, start, end, manual_file, output_dir)."""
        raise NotImplementedError

    def compare_job(self) -> Callable:
        """The view model function that runs Compare: f(settings, start, end, manual_file, hris_file, hris_settings, output_dir)."""
        raise NotImplementedError

    def add_fields_before_dates(self, form: QVBoxLayout) -> None:
        """Add rows above the start and end dates."""

    def add_extra_fields(self, form: QVBoxLayout) -> None:
        """Add rows after the settings fields."""

    def extra_settings(self) -> dict:
        """Settings from the extra fields, added to the template settings."""
        return {}

    def load_extra_settings(self, settings: dict) -> None:
        """Fill the extra fields from a template's settings."""

    def clear_extra_fields(self) -> None:
        """Reset the extra fields."""

    # --- layout -----------------------------------------------------------------------

    def _build_left_panel(self) -> QVBoxLayout:
        left_panel = QVBoxLayout()
        left_panel.setSpacing(14)
        header, _ = page_header(self.page_title, self.page_subtitle)
        left_panel.addLayout(header)

        self.manual_slot = FileSlot(self.manual_label)
        self.hris_slot = FileSlot(self.hris_label, note="Compare only")
        files = Card("Files", "Drop a file on a box, or click it to browse.")
        files.body.addWidget(self.manual_slot)
        files.body.addWidget(self.hris_slot)

        # The Files card scrolls when the window is short; the buttons below stay in place
        files_widget = QWidget()
        files_box = QVBoxLayout(files_widget)
        files_box.setContentsMargins(0, 0, 0, 0)
        files_box.addWidget(files)
        files_box.addStretch(1)
        left_panel.addWidget(self._scroll_area(files_widget), 1)

        self.btn_extract = QPushButton("📊 Extract Data")
        self.btn_extract.setObjectName("Primary")
        self.btn_compare = QPushButton("🔍 Compare Data")
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        for button, action in ((self.btn_extract, self.on_extract), (self.btn_compare, self.on_compare)):
            button.setFixedHeight(42)
            button.clicked.connect(action)
            buttons.addWidget(button, 1)
        left_panel.addLayout(buttons)
        return left_panel

    def _build_right_panel(self) -> QWidget:
        right_widget = QWidget()
        right_panel = QVBoxLayout(right_widget)
        right_panel.setContentsMargins(0, 0, 0, 0)

        self.template_bar = TemplateBar(self.on_template_selected)
        self.template_bar.btn_save.clicked.connect(self.on_save_template)
        self.template_bar.btn_new.clicked.connect(self.on_new_template)
        template_bar_widget = QWidget()
        template_bar_widget.setLayout(self.template_bar)
        # Line up with the form fields below (which leave room for the scroll bar)
        self.template_bar.setContentsMargins(0, 0, 14, 0)
        right_panel.addWidget(template_bar_widget)

        # Labels above their boxes, top to bottom
        form_layout = QVBoxLayout()
        form_layout.setSpacing(2)

        self.add_fields_before_dates(form_layout)
        self.period_date_widget = PeriodDateWidget()
        form_layout.addWidget(self.period_date_widget)
        form_layout.addSpacing(8)

        self.company_codes_layout = CompanyCodeCheckbox()
        self.company_codes_layout.layout().setContentsMargins(0, 0, 0, 0)
        form_layout.addWidget(field_label("Company Codes"))
        form_layout.addWidget(self.company_codes_layout)
        form_layout.addSpacing(8)

        self.form_field_group = FormFieldGroup(self.field_configs, form_layout)
        self.multi_text_field_group = MultiTextFieldGroup(self.text_configs, form_layout)
        self.add_extra_fields(form_layout)

        # The form scrolls when the window is short, so the app fits small screens
        form_widget = QWidget()
        form_box = QVBoxLayout(form_widget)
        form_box.setContentsMargins(0, 0, 14, 0)  # room for the scroll bar
        form_box.addLayout(form_layout)
        form_box.addStretch(1)

        right_panel.addWidget(self._scroll_area(form_widget), 1)
        apply_settings_form_style(right_widget)
        card = Card("Settings")
        card.body.addWidget(right_widget, 1)
        return card

    @staticmethod
    def _scroll_area(content: QWidget) -> QScrollArea:
        """A frameless, vertical-only scroll area on the page's own background."""
        scroll = QScrollArea()
        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        # Same background as the page, not a separate box
        scroll.viewport().setAutoFillBackground(False)
        content.setAutoFillBackground(False)
        return scroll

    # --- templates --------------------------------------------------------------------

    def load_templates_to_dropdown(self):
        dropdown = self.template_bar.template_dropdown
        dropdown.blockSignals(True)
        dropdown.clear()
        dropdown.addItem("Select Template")
        self.templates = self.template_vm.get_templates(template_type=self.template_type)
        for t in self.templates:
            dropdown.addItem(t.name)
        dropdown.blockSignals(False)

    def on_template_selected(self, index):
        if index <= 0:
            self.current_template_index = None
            self._clear_fields()
            return
        self.current_template_index = index - 1
        self._load_settings_to_fields(self.templates[self.current_template_index])

    def _clear_fields(self):
        self.company_codes_layout.clear_checked()
        self.form_field_group.clear_fields()
        self.multi_text_field_group.clear_fields()
        self.clear_extra_fields()

    def _load_settings_to_fields(self, template: Template):
        settings = template.settings
        self.company_codes_layout.load_settings(settings)
        self.form_field_group.load_settings(settings)
        self.multi_text_field_group.load_settings(settings)
        self.load_extra_settings(settings)

    def on_save_template(self):
        """Overwrite the selected template with the current form values."""
        dropdown = self.template_bar.template_dropdown
        index = dropdown.currentIndex()
        if index <= 0 or self.current_template_index is None:
            return

        name = dropdown.currentText()
        confirm = QMessageBox.question(
            self,
            "Confirm Overwrite",
            f"Are you sure you want to overwrite the template '{name}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return

        settings = self.collect_settings_from_fields()
        if settings == {}:
            # The form check failed and already showed why; never save empty settings
            return

        self.template_vm.update_template(
            identifier={"name": name, "template_type": self.template_type},
            name=name,
            template_type=self.template_type,
            settings=settings,
        )
        self.load_templates_to_dropdown()
        dropdown.setCurrentIndex(index)

    def on_new_template(self):
        name, ok = QInputDialog.getText(self, "New Template", "Enter template name:")
        name = name.strip()
        if not ok or not name:
            return

        settings = self.collect_settings_from_fields()
        if settings == {}:
            return

        self.template_vm.add_template(name, self.template_type, settings)
        self.load_templates_to_dropdown()

        dropdown = self.template_bar.template_dropdown
        for i in range(dropdown.count()):
            if dropdown.itemText(i) == name:
                dropdown.setCurrentIndex(i)
                break

    def collect_settings_from_fields(self) -> dict:
        """The form values as template settings, or {} after showing a warning."""
        for check in (
            self.company_codes_layout.has_checked_codes,
            self.form_field_group.validate_fields,
            self.multi_text_field_group.validate_fields,
        ):
            ok, message = check()
            if not ok:
                QMessageBox.warning(self, "Warning", message)
                return {}

        settings = {}
        settings.update(self.company_codes_layout.get_company_codes())
        settings.update(self.form_field_group.get_field_values())
        settings.update(self.multi_text_field_group.get_field_values())
        settings.update(self.extra_settings())
        return settings

    def run_settings(self) -> dict:
        """The form values plus the selected template's name, which goes into the output
        file names. Not saved in the template. {} after showing a warning."""
        settings = self.collect_settings_from_fields()
        if settings:
            template = self.templates[self.current_template_index] if self.current_template_index is not None else None
            settings["template_name"] = template.name if template else ""
        return settings

    # --- Extract and Compare ----------------------------------------------------------

    def _period(self) -> tuple[str, str]:
        start = self.period_date_widget.start_date_picker.date().toString("yyyy-MM-dd")
        end = self.period_date_widget.end_date_picker.date().toString("yyyy-MM-dd")
        return start, end

    def _check_slots(self, slots: list[FileSlot]) -> bool:
        for slot in slots:
            ok, message = slot.validate_file()
            if not ok:
                QMessageBox.warning(self, "Warning", message)
                return False
        return True

    def on_extract(self):
        settings = self.run_settings()
        if settings == {}:
            return
        if not self._check_slots([self.manual_slot]):
            return
        ok, output_dir = choose_output_dir(self, self.manual_slot.file_path)
        if not ok:
            return
        start, end = self._period()
        self._run(
            "Extracting data...", "extraction",
            self.extract_job(), settings, start, end, self.manual_slot.file_path, output_dir,
            details=self._run_details(settings, start, end, self.manual_slot.file_path),
        )

    def on_compare(self):
        settings = self.run_settings()
        if settings == {}:
            return
        if not self._check_slots([self.manual_slot, self.hris_slot]):
            return
        hris_settings = self._hris_settings()
        if hris_settings is None:
            return
        ok, output_dir = choose_output_dir(self, self.manual_slot.file_path)
        if not ok:
            return
        start, end = self._period()
        self._run(
            "Comparing data...", "comparison",
            self.compare_job(), settings, start, end,
            self.manual_slot.file_path, self.hris_slot.file_path, hris_settings, output_dir,
            details=self._run_details(settings, start, end, self.manual_slot.file_path, self.hris_slot.file_path),
        )

    def _hris_settings(self) -> dict | None:
        """The HRIS export layout from the "HRIS" template, edited in the Templates tab."""
        for template in self.template_vm.get_templates(template_type=self.hris_template_type):
            if template.name == HRIS_TEMPLATE_NAME:
                return dict(template.settings)
        QMessageBox.warning(
            self, "Warning",
            f"The {HRIS_TEMPLATE_NAME} template ({self.hris_template_type}) is missing. "
            "Restart Cellmate to add it again.",
        )
        return None

    @staticmethod
    def _run_details(settings: dict, start: str, end: str, *files: str) -> str:
        """The line under a run's heading in the log: the files, the period and the template."""
        period = start if start == end else f"{start} to {end}"
        parts = [Path(f).name for f in files] + [period]
        if settings.get("template_name"):
            parts.append(f"template {settings['template_name']}")
        return " · ".join(parts)

    def _run(self, message: str, action: str, job: Callable, *args, details: str = "") -> None:
        """Run a job on a background thread with a loading dialog, then report the result."""
        self.worker = Worker(job, *args)
        self.loading_dialog = LoadingDialog(message, self.worker, self)
        job_name = {"extraction": "Extract", "comparison": "Compare"}.get(action, action.capitalize())
        self.log_panel.start_run(self.worker, f"{self.page_title} · {job_name}", details)
        self.worker.finished.connect(lambda result: self._on_finished(action, result))
        self.worker.error.connect(lambda error: self._on_error(action, error))
        self.worker.cancelled.connect(self.loading_dialog.finish)
        self.worker.start()
        self.loading_dialog.show()

    def _on_finished(self, action: str, result) -> None:
        self.loading_dialog.finish()
        if result.success and not result.data:
            QMessageBox.information(
                self, "Nothing Saved",
                f"Data {action} finished, but no file was saved: none of the selected companies "
                "has data in the selected dates. See the log.",
            )
        elif result.success:
            QMessageBox.information(self, "Success", f"Data {action} completed successfully.")
        else:
            QMessageBox.warning(self, "Warning", f"Data {action} failed:\n\n{result.message}")

    def _on_error(self, action: str, error_msg: str) -> None:
        self.loading_dialog.finish()
        QMessageBox.critical(self, "Error", f"An error occurred during {action}: {error_msg}")
