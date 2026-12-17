from PySide6.QtCore import QDate
from PySide6.QtWidgets import QDateEdit, QGridLayout, QWidget

from ui.widget.form_field_group import field_label
from ui.widget.period_dropdown import PeriodDropdown
from ui.widget.settings_form_style import FIELD_HEIGHT


class PeriodDateWidget(QWidget):
    """Period on its own line, then Start Date and End Date side by side, labels above."""

    def __init__(self):
        super().__init__()
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(12)
        layout.setVerticalSpacing(2)
        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(1, 1)

        self.period_dropdown = PeriodDropdown()
        self.period_dropdown.setFixedHeight(FIELD_HEIGHT)

        self.start_date_picker = QDateEdit()
        self.end_date_picker = QDateEdit()
        self.configure_date_picker(self.start_date_picker)
        self.configure_date_picker(self.end_date_picker)
        self.start_date_picker.setFixedHeight(FIELD_HEIGHT)
        self.end_date_picker.setFixedHeight(FIELD_HEIGHT)

        layout.addWidget(field_label("Period"), 0, 0, 1, 2)
        layout.addWidget(self.period_dropdown, 1, 0, 1, 2)
        layout.setRowMinimumHeight(2, 8)
        layout.addWidget(field_label("Start Date"), 3, 0)
        layout.addWidget(field_label("End Date"), 3, 1)
        layout.addWidget(self.start_date_picker, 4, 0)
        layout.addWidget(self.end_date_picker, 4, 1)

    def configure_date_picker(self, date_picker):
        yesterday = QDate.currentDate().addDays(-1)
        date_picker.setDate(yesterday)
        date_picker.setCalendarPopup(True)
