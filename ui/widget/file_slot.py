import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QLabel, QSizePolicy, QToolButton, QVBoxLayout,
)

from ui.widget import theme

EXCEL_EXTENSIONS = (".xlsx", ".xls")


class _ElidedLabel(QLabel):
    """A label that shows its text on up to two lines to fit its current width.

    A long text wraps onto a second line (at a space when there is one). Text that
    still doesn't fit is shortened in the middle of the second line, so the end
    (e.g. ".xlsx") stays visible.
    """

    MAX_LINES = 2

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
        text = self._full_text
        fm = self.fontMetrics()
        width = max(self.width(), 20)
        if fm.horizontalAdvance(text) <= width:
            shown = text
        else:
            # Longest start that fits on the first line, broken at a space if one is near the end
            fit = 1
            while fit < len(text) and fm.horizontalAdvance(text[:fit + 1]) <= width:
                fit += 1
            space = text.rfind(" ", 0, fit + 1)
            cut = space + 1 if space > fit // 2 else fit
            first, rest = text[:cut].rstrip(), text[cut:].lstrip()
            shown = first + "\n" + fm.elidedText(rest, Qt.ElideMiddle, width)
        if shown != self.text():
            self.setText(shown)


class FileSlot(QFrame):
    """One box for one required file: the label, a tick when loaded and a clear button on
    the first line, and the filename on its own full-width line below.

    An optional note shows in small grey text next to the label, e.g. "Compare only".

    Drop an Excel file on the row, or click it to browse. Pages read `file_path`
    and call `validate_file()`.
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

        self.title = QLabel(label)
        self.title.setStyleSheet("font-weight: bold;")
        self.note = QLabel(note)
        self.note.setVisible(bool(note))

        self.name = _ElidedLabel()

        self.tick = QLabel("✔")

        self.clear_button = QToolButton()
        self.clear_button.setText("✕")
        self.clear_button.setToolTip("Clear")
        self.clear_button.setCursor(Qt.ArrowCursor)
        self.clear_button.setAutoRaise(True)
        self.clear_button.clicked.connect(self.clear)

        # Keep their space when hidden, so the box doesn't change height when a file is added
        for w in (self.tick, self.clear_button):
            policy = w.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            w.setSizePolicy(policy)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(self.title)
        top.addWidget(self.note)
        top.addStretch(1)
        top.addWidget(self.tick)
        top.addWidget(self.clear_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 6, 8)
        layout.setSpacing(2)
        layout.addLayout(top)
        layout.addWidget(self.name)

        self._set_highlight(False)
        self._refresh()
        theme.on_mode_change(self, self._apply_style)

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
            self.setToolTip(self.file_path)
        else:
            self.name.set_full_text("Drop or browse")
            self.setToolTip(f"Drop the {self.label} Excel file here, or click to browse")
        self._set_highlight(False)

    def _set_highlight(self, on: bool) -> None:
        self._highlight = on
        self._apply_style()

    def _apply_style(self) -> None:
        """Set the colours for the current light or dark mode."""
        muted = theme.muted()
        border = "palette(highlight)" if self._highlight else muted
        style = "dashed" if not self.file_path and not self._highlight else "solid"
        self.setStyleSheet(
            f"#FileSlot {{ border: 1px {style} {border}; border-radius: 6px; }}"
        )
        self.note.setStyleSheet(f"color: {muted}; font-size: 11px;")
        self.name.setStyleSheet(f"color: {theme.text()};" if self.file_path else f"color: {muted}; font-style: italic;")
        self.tick.setStyleSheet(f"color: {theme.tone('ok')}; font-weight: bold;")
        self.clear_button.setStyleSheet(
            f"QToolButton {{ border: none; color: {muted}; padding: 2px 4px; }}"
            f"QToolButton:hover {{ color: {theme.text()}; }}"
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
