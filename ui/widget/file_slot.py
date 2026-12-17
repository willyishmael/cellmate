import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLabel, QSizePolicy, QToolButton

EXCEL_EXTENSIONS = (".xlsx", ".xls")


class _ElidedLabel(QLabel):
    """A label that shortens its text in the middle to fit its current width."""

    def __init__(self):
        super().__init__()
        self._full_text = ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setTextInteractionFlags(Qt.NoTextInteraction)

    def set_full_text(self, text: str) -> None:
        self._full_text = text
        self._elide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        self.setText(self.fontMetrics().elidedText(self._full_text, Qt.ElideMiddle, max(self.width(), 20)))


class FileSlot(QFrame):
    """One slim row for one required file: label, filename, a tick when loaded, and a clear button.

    An optional note shows in small grey text at the right end, e.g. "Compare only".

    Drop an Excel file on the row, or click it to browse. Pages read `file_path`
    and call `validate_file()`, the same as with the old DropArea.
    """

    file_changed = Signal(object)  # the new path, or None when cleared

    def __init__(self, label: str, note: str = "", parent=None):
        super().__init__(parent)
        self.label = label
        self.file_path: str | None = None

        self.setObjectName("FileSlot")
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumHeight(40)

        self.title = QLabel(label)
        self.title.setStyleSheet("font-weight: bold;")

        self.name = _ElidedLabel()

        self.note = QLabel(note)
        self.note.setStyleSheet("color: palette(mid); font-size: 11px;")
        self.note.setVisible(bool(note))

        self.tick = QLabel("✔")
        self.tick.setStyleSheet("color: #2e9d4f; font-weight: bold;")

        self.clear_button = QToolButton()
        self.clear_button.setText("✕")
        self.clear_button.setToolTip("Clear")
        self.clear_button.setCursor(Qt.ArrowCursor)
        self.clear_button.setAutoRaise(True)
        self.clear_button.clicked.connect(self.clear)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 6, 4)
        layout.setSpacing(8)
        layout.addWidget(self.title)
        layout.addWidget(self.name, 1)
        layout.addWidget(self.note)
        layout.addWidget(self.tick)
        layout.addWidget(self.clear_button)

        self._set_highlight(False)
        self._refresh()

    # --- public API ---------------------------------------------------------------

    def set_file(self, path: str) -> None:
        self.file_path = path
        self._refresh()
        self.file_changed.emit(path)

    def clear(self) -> None:
        self.file_path = None
        self._refresh()
        self.file_changed.emit(None)

    def validate_file(self) -> tuple[bool, str]:
        """Return (True, "") when a file is loaded, else (False, message naming this slot)."""
        if not self.file_path:
            return False, f"Please add the {self.label} file."
        return True, ""

    @staticmethod
    def align_labels(slots: list["FileSlot"]) -> None:
        """Give the slots' labels one width, so their filenames line up."""
        width = max(s.title.sizeHint().width() for s in slots)
        for s in slots:
            s.title.setFixedWidth(width)

    # --- drop and browse ------------------------------------------------------------

    def dragEnterEvent(self, event):
        if self._excel_path(event) is not None:
            event.acceptProposedAction()
            self._set_highlight(True)
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self._set_highlight(False)

    def dropEvent(self, event):
        self._set_highlight(False)
        path = self._excel_path(event)
        if path is not None:
            self.set_file(path)
            event.acceptProposedAction()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.browse()
        super().mouseReleaseEvent(event)

    def browse(self) -> None:
        start_dir = os.path.dirname(self.file_path) if self.file_path else ""
        path, _ = QFileDialog.getOpenFileName(
            self, f"Choose the {self.label} file", start_dir, "Excel files (*.xlsx *.xls)"
        )
        if path:
            self.set_file(path)

    # --- display --------------------------------------------------------------------

    def _refresh(self) -> None:
        loaded = bool(self.file_path)
        self.tick.setVisible(loaded)
        self.clear_button.setVisible(loaded)
        if loaded:
            self.name.set_full_text(os.path.basename(self.file_path))
            self.name.setStyleSheet("")
            self.setToolTip(self.file_path)
        else:
            self.name.set_full_text("Drop or browse")
            self.name.setStyleSheet("color: palette(mid); font-style: italic;")
            self.setToolTip(f"Drop the {self.label} Excel file here, or click to browse")
        self._set_highlight(False)

    def _set_highlight(self, on: bool) -> None:
        border = "palette(highlight)" if on else "palette(mid)"
        style = "dashed" if not self.file_path and not on else "solid"
        self.setStyleSheet(
            f"#FileSlot {{ border: 1px {style} {border}; border-radius: 6px; }}"
        )

    @staticmethod
    def _excel_path(event) -> str | None:
        mime = event.mimeData()
        if not mime.hasUrls():
            return None
        urls = mime.urls()
        if not urls:
            return None
        path = urls[0].toLocalFile()
        return path if path.lower().endswith(EXCEL_EXTENSIONS) else None
