from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import QApplication, QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget
import logging
import os
import webbrowser
import subprocess
import sys

from model.helper.app_data import user_templates_path
from model.helper.update_checker import compare_versions, fetch_latest_release, DEFAULT_REPO
from model.version import get_version
from ui.widget.card import PAGE_MARGINS, Badge, Card, Columns, PathLabel, apply_card_style, label, page_header, scroll
from ui.widget.save_location_widget import SaveLocationWidget

logger = logging.getLogger(__name__)

DESCRIPTION = ("Splits attendance and overtime reports by company, compares them with HRIS "
               "and checks every overtime row.")


class SettingsPage(QWidget):
    """Where output files are saved, the templates file, and the app version with its update check."""

    def __init__(self):
        super().__init__()
        apply_card_style(self)
        self._app_version = get_version()
        self._worker = None
        self._checked_on_show = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(*PAGE_MARGINS)
        layout.setSpacing(14)
        header, _ = page_header("Settings", "Where files are saved, your templates file, and app info.")
        layout.addLayout(header)

        # Output files
        output = Card("Output files", "Where Extract, Compare and the Department Check save their files.")
        self.save_location = SaveLocationWidget()
        output.body.addWidget(self.save_location)

        # Templates file
        templates = Card("Templates file",
                         "Your templates are saved here. Use Import and Export on the Templates tab to share them.")
        self.templates_path = PathLabel(str(user_templates_path()))
        templates.body.addWidget(self.templates_path)
        row = QHBoxLayout()
        btn_open_folder = QPushButton("📁 Open folder")
        btn_open_folder.clicked.connect(self._open_templates_folder)
        row.addWidget(btn_open_folder)
        self.btn_copy_path = QPushButton("Copy path")
        self.btn_copy_path.clicked.connect(self._copy_templates_path)
        row.addWidget(self.btn_copy_path)
        row.addStretch(1)
        templates.body.addLayout(row)

        # About
        about = Card("Cellmate")
        version_row = QHBoxLayout()
        version_row.setSpacing(10)
        version_row.addWidget(label(f"Version <b>{self._app_version}</b>"))
        self.update_badge = Badge("Not checked", "muted")
        version_row.addWidget(self.update_badge)
        self.update_link = label("")
        self.update_link.setOpenExternalLinks(True)
        self.update_link.hide()
        version_row.addWidget(self.update_link)
        version_row.addStretch(1)
        about.body.addLayout(version_row)
        about.body.addWidget(label(DESCRIPTION, "Muted", wrap=True))
        people = QGridLayout()
        people.setHorizontalSpacing(16)
        people.setVerticalSpacing(6)
        for r, (key, value) in enumerate([("Author", "William Tangka"), ("Contact", "wtangka22@gmail.com")]):
            people.addWidget(label(key, "Muted"), r, 0)
            people.addWidget(label(value), r, 1)
        people.setColumnStretch(1, 1)
        about.body.addLayout(people)
        row = QHBoxLayout()
        self.btn_view_releases = QPushButton("🔗 View releases")
        self.btn_view_releases.clicked.connect(self._open_releases_page)
        row.addWidget(self.btn_view_releases)
        row.addStretch(1)
        about.body.addLayout(row)

        self.columns = Columns(left=[output, templates], right=[about])
        layout.addWidget(scroll(self.columns), 1)

    def showEvent(self, event):
        super().showEvent(event)
        # Run update check once when the page is first shown
        if not self._checked_on_show:
            self._checked_on_show = True
            self._on_check_updates()

    def _open_templates_folder(self):
        path = str(user_templates_path().parent)
        try:
            if sys.platform == 'darwin':  # macOS
                subprocess.Popen(['open', path])
            elif sys.platform == 'win32':  # Windows
                subprocess.Popen(['explorer', path])
            else:  # Linux
                subprocess.Popen(['xdg-open', path])
        except Exception:
            logger.exception("Error opening folder")

    def _copy_templates_path(self):
        QApplication.clipboard().setText(self.templates_path.path())
        self.btn_copy_path.setText("Copied")
        QTimer.singleShot(1500, lambda: self.btn_copy_path.setText("Copy path"))

    def _open_releases_page(self):
        # Open the repository releases page in the default browser.
        repo = os.environ.get("GITHUB_REPO") or DEFAULT_REPO
        url = f"https://github.com/{repo}/releases"
        try:
            webbrowser.open(url)
        except Exception:
            logger.exception("Error opening releases page")

    def _set_status(self, text: str, tone: str, tooltip: str = "", link: str = ""):
        """Show the update status as a badge. tone is "ok", "warn", "ahead", "error" or "muted".
        link is the release page, shown next to the badge when an update is available."""
        self.update_badge.set_badge(text, tone)
        self.update_badge.setToolTip(tooltip)
        self.update_link.setText(f"<a href='{link}'>Get it on GitHub</a>" if link else "")
        self.update_link.setVisible(bool(link))

    def _on_check_updates(self):
        if self._worker and self._worker.isRunning():
            return
        self._set_status("Checking for updates...", "muted")
        self.btn_view_releases.setEnabled(False)
        self._worker = _UpdateCheckWorker(self._app_version)
        self._worker.result.connect(self._on_update_result)
        self._worker.error.connect(self._on_update_error)
        self._worker.finished.connect(lambda: self.btn_view_releases.setEnabled(True))
        self._worker.start()

    def _on_update_result(self, status: str, latest_version: str, url: str):
        latest = f"Latest release: {latest_version}"
        if status == "update":
            self._set_status(f"Update available: {latest_version}", "warn", latest, url)
        elif status == "current":
            self._set_status("✓ Up to date", "ok", latest)
        elif status == "ahead":
            self._set_status(f"Ahead of the latest release ({latest_version})", "ahead", latest)
        else:
            self._set_status("Update status unknown", "muted", latest)

    def _on_update_error(self, message: str):
        self._set_status("Update check failed", "error", message)


class _UpdateCheckWorker(QThread):
    result = Signal(str, str, str)  # status, latest_version, url
    error = Signal(str)

    def __init__(self, current_version: str):
        super().__init__()
        self._current_version = current_version

    def run(self):
        try:
            latest, url = fetch_latest_release()
            cmp_result = compare_versions(self._current_version, latest)
            if cmp_result < 0:
                self.result.emit("update", latest, url)
            elif cmp_result == 0:
                self.result.emit("current", latest, url)
            else:
                self.result.emit("ahead", latest, url)
        except Exception as e:  # pragma: no cover - UI thread error surface
            self.error.emit(str(e))
