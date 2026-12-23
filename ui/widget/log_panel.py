"""A panel that shows the log lines of the runs started from one page, as indented columns."""

import logging
from datetime import datetime

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout, QWidget

from model.helper.log_parts import of
from ui.widget import theme
from ui.widget.log_render import ERROR, INFO, WARNING, LogDocument

REDRAW_MS = 50  # lines arrive in bursts; draw at most this often


class _Bridge(QObject):
    """Carries log records from any thread to the panels on the UI thread."""

    record = Signal(object)


class _PanelHandler(logging.Handler):
    def __init__(self, bridge: _Bridge):
        super().__init__(level=logging.INFO)
        self.bridge = bridge

    def emit(self, record: logging.LogRecord) -> None:
        self.bridge.record.emit(record)


_bridge: _Bridge | None = None


def _get_bridge() -> _Bridge:
    """Attach one handler to the root logger, the first time a panel is made."""
    global _bridge
    if _bridge is None:
        _bridge = _Bridge()
        logging.getLogger().addHandler(_PanelHandler(_bridge))
    return _bridge


def _mix(a: QColor, b: QColor, share: float) -> str:
    """share of a, the rest b, as #rrggbb (rich text has no see-through colours)."""
    return QColor(*(round(x * share + y * (1 - share)) for x, y in
                    zip((a.red(), a.green(), a.blue()), (b.red(), b.green(), b.blue())))).name()


def colours() -> dict[str, str]:
    """The colours the log is drawn in, for the current light or dark mode."""
    palette = QApplication.palette()
    text, base = palette.color(QPalette.WindowText), palette.color(QPalette.Base)
    return {
        "text": text.name(),
        "muted": _mix(text, base, 0.55),
        "warn": theme.tone("warn"),
        "error": theme.tone("error"),
        "ok": theme.tone("ok"),
        "accent": theme.accent(),
    }


class LogPanel(QWidget):
    """Log lines from this page's runs: a heading per run and per sheet, with the lines
    indented below, and each warning about a row as one line of columns.

    Call start_run(worker, title, details) when a run starts; only lines logged on that
    worker's thread are shown here, and a last line sums the run up when it ends.
    """

    def __init__(self, placeholder: str = "Logs from Extract and Compare show here.", parent=None):
        super().__init__(parent)
        self._thread_id: int | None = None
        self.document = LogDocument()

        title = QLabel("Log")
        title.setStyleSheet("font-weight: bold;")
        clear_button = QPushButton("Clear")
        clear_button.clicked.connect(self.clear)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(clear_button)

        self.text = QTextBrowser()
        self.text.setOpenLinks(False)
        self.text.setPlaceholderText(placeholder)
        # Small by default so the form keeps its room; drag the divider to see more
        self.text.setMinimumHeight(self.text.fontMetrics().lineSpacing() * 3 + 12)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(4)
        layout.addLayout(header)
        layout.addWidget(self.text)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(REDRAW_MS)
        self._timer.timeout.connect(self._redraw)

        _get_bridge().record.connect(self._on_record)
        theme.on_mode_change(self, self._redraw)

    # --- public API -------------------------------------------------------------------

    def start_run(self, worker, title: str, details: str = "") -> None:
        """Show the lines logged by this worker from now on, under a heading."""
        worker.started_in_thread.connect(self._set_thread)
        worker.ended_in_thread.connect(self._end_thread)
        worker.finished.connect(lambda result: self._end_run(bool(getattr(result, "success", False))))
        worker.error.connect(lambda _message: self._end_run(False))
        self.document.start_run(title, f"{datetime.now():%H:%M:%S}", details)
        self._redraw_soon()

    def clear(self) -> None:
        self.document.clear()
        self.text.clear()

    # --- lines ------------------------------------------------------------------------

    def _set_thread(self, thread_id: int) -> None:
        self._thread_id = thread_id

    def _end_thread(self, thread_id: int) -> None:
        if self._thread_id == thread_id:
            self._thread_id = None

    def _end_run(self, ok: bool) -> None:
        self.document.end_run(ok)
        self._redraw_soon()

    def _on_record(self, record: logging.LogRecord) -> None:
        if self._thread_id is None or record.thread != self._thread_id:
            return
        level = ERROR if record.levelno >= logging.ERROR else WARNING if record.levelno >= logging.WARNING else INFO
        error_text = str(record.exc_info[1]) if record.exc_info and record.exc_info[1] is not None else ""
        self.document.add(level, of(record), record.getMessage(), error_text)
        self._redraw_soon()

    def _redraw_soon(self) -> None:
        if not self._timer.isActive():
            self._timer.start()

    def _redraw(self) -> None:
        if not self.document.entries:
            self.text.clear()
            return
        self.text.setHtml(self.document.html(colours()))
        bar = self.text.verticalScrollBar()
        bar.setValue(bar.maximum())
