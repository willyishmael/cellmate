from PySide6.QtWidgets import (
    QMainWindow, QWidget, QStackedWidget, QTabWidget,
    QVBoxLayout
)

from model.version import get_version
from ui.page.attendance_page import AttendancePage
from ui.page.overtime_page import OvertimePage
from ui.page.overtime_optdrv_page import OvertimeOptDrvPage
from ui.page.department_check_page import DepartmentCheckPage
from ui.page.template_page import TemplatePage
from ui.page.settings_page import SettingsPage
from view_model.template_view_model import TemplateViewModel

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Cellmate {get_version()}")
        self.setGeometry(200, 200, 800, 600)

        # Central widget with stacked pages
        self.stacked = QStackedWidget()

        # Placeholder pages
        self.template_vm = TemplateViewModel()
        self.attendance_page = AttendancePage(self.template_vm)
        self.overtime_page = OvertimePage(template_vm=self.template_vm)
        self.overtime_optdrv_page = OvertimeOptDrvPage(self.template_vm)
        self.department_check_page = DepartmentCheckPage(self.template_vm)
        self.templates_page = TemplatePage(self.template_vm)
        self.settings_page = SettingsPage(is_busy=self._is_running)

        self.stacked.addWidget(self.attendance_page)  # index 0
        self.stacked.addWidget(self.overtime_page)    # index 1
        self.stacked.addWidget(self.overtime_optdrv_page)    # index 2
        self.stacked.addWidget(self.department_check_page)  # index 3
        self.stacked.addWidget(self.templates_page)   # index 4
        self.stacked.addWidget(self.settings_page)    # index 5

        # Replace navigation layout with QTabWidget
        self.tabs = QTabWidget()
        self.tabs.addTab(self.attendance_page, "Attendance")
        self.tabs.addTab(self.overtime_page, "Overtime")
        self.tabs.addTab(self.overtime_optdrv_page, "Overtime OPTDRV")
        self.tabs.addTab(self.department_check_page, "Department Check")
        self.tabs.addTab(self.templates_page, "Templates")
        self.tabs.addTab(self.settings_page, "Settings")

        # Set up the main layout
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.addWidget(self.tabs)

        main_container = QWidget()
        main_container.setLayout(main_layout)
        self.setCentralWidget(main_container)

    def _is_running(self) -> bool:
        """Whether Extract, Compare or the Department Check is running on any tab."""
        pages = (self.attendance_page, self.overtime_page, self.overtime_optdrv_page, self.department_check_page)
        return any(getattr(page, "worker", None) is not None and page.worker.isRunning() for page in pages)
