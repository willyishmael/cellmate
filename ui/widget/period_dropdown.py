from datetime import datetime, timedelta

from PySide6.QtWidgets import QComboBox


def period_label(start_year: int, start_month: int, end_year: int, end_month: int) -> str:
    """'November to December 2026', or 'December 2026 to January 2027' across a year change."""
    start = datetime(start_year, start_month, 1).strftime("%B")
    end = datetime(end_year, end_month, 1).strftime("%B")
    if start_year == end_year:
        return f"{start} to {end} {end_year}"
    return f"{start} {start_year} to {end} {end_year}"


class PeriodDropdown(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.populate_period_dropdown()

    def populate_period_dropdown(self):
        """Populate the dropdown with period options and auto-select the appropriate period."""
        today = datetime.now()
        yesterday = today - timedelta(days=1)

        # Determine the current period based on yesterday's date
        if yesterday.day >= 26:
            start_month = yesterday.month
            start_year = yesterday.year
            end_month = (yesterday.month % 12) + 1
            end_year = yesterday.year if yesterday.month < 12 else yesterday.year + 1
        else:
            start_month = (yesterday.month - 2) % 12 + 1
            start_year = yesterday.year if yesterday.month > 1 else yesterday.year - 1
            end_month = yesterday.month
            end_year = yesterday.year

        # The current period, then the 11 before it
        self.addItem(period_label(start_year, start_month, end_year, end_month))
        for i in range(1, 12):
            start_date = datetime(start_year, start_month, 1) - timedelta(days=1)
            end_date = datetime(end_year, end_month, 1) - timedelta(days=1)
            start_month = start_date.month
            start_year = start_date.year
            end_month = end_date.month
            end_year = end_date.year
            self.addItem(period_label(start_year, start_month, end_year, end_month))

        # Auto-select the first item (current period)
        self.setCurrentIndex(0)
