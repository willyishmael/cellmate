from PySide6.QtWidgets import (
    QButtonGroup, QFileDialog, QHBoxLayout, QLabel, QPushButton, QRadioButton, QVBoxLayout, QWidget,
)

from model.helper import app_settings
from model.helper.app_settings import ASK, FOLDER, NEXT_TO_REPORT


class SaveLocationWidget(QWidget):
    """Where output files are saved: next to the manual report, ask each time, or a fixed folder.

    Each change is saved straight away in settings.json.
    """

    LABELS = {
        NEXT_TO_REPORT: "Next to the manual report",
        ASK: "Ask each time",
        FOLDER: "This folder:",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        title = QLabel("<b>Where output files are saved</b>")
        title.setStyleSheet("font-size: 13px;")
        layout.addWidget(title)

        self.group = QButtonGroup(self)
        self.buttons: dict[str, QRadioButton] = {}
        for mode, text in self.LABELS.items():
            button = QRadioButton(text)
            self.group.addButton(button)
            self.buttons[mode] = button
            if mode == FOLDER:
                row = QHBoxLayout()
                row.setContentsMargins(0, 0, 0, 0)
                row.addWidget(button)
                self.folder_label = QLabel()
                row.addWidget(self.folder_label)
                self.btn_browse = QPushButton("Browse...")
                self.btn_browse.clicked.connect(self._browse)
                row.addWidget(self.btn_browse)
                row.addStretch(1)
                layout.addLayout(row)
            else:
                layout.addWidget(button)

        self.mode, self.folder = app_settings.get_save_location()
        self._show()
        self.group.buttonClicked.connect(self._on_choice)

    def _show(self) -> None:
        self.buttons[self.mode].setChecked(True)
        self.folder_label.setText(self.folder or "(none chosen)")

    def _on_choice(self, button) -> None:
        mode = next(m for m, b in self.buttons.items() if b is button)
        if mode == FOLDER and not self.folder:
            # A fixed folder needs a folder: choose one now, or keep the old choice
            if not self._browse():
                self._show()
            return
        self._save(mode, self.folder)

    def _browse(self) -> bool:
        """Choose the fixed folder. Returns False if cancelled."""
        folder = QFileDialog.getExistingDirectory(self, "Folder for output files", self.folder)
        if not folder:
            return False
        self._save(FOLDER, folder)
        return True

    def _save(self, mode: str, folder: str) -> None:
        app_settings.set_save_location(mode, folder)
        self.mode, self.folder = mode, folder
        self._show()
