"""A panel that shows the log lines of the runs started from one page."""

import html
import logging
from datetime import datetime

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from ui.widget import theme

MAX_LINES = 2000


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


class LogPanel(QWidget):
    """Log lines from this page's runs. Warnings show in orange, errors in red.

    Call start_run(worker, name) when a run starts; only lines logged on that
    worker's thread are shown here.
    """

    def __init__(self, placeholder: str = "Logs from Extract and Compare show here.", parent=None):
        super().__init__(parent)
        self._thread_id: int | None = None
        self._lines: list[tuple[str, str]] = []  # (tone, text), kept to redraw on a light/dark switch

        title = QLabel("Log")
        title.setStyleSheet("font-weight: bold;")
        clear_button = QPushButton("Clear")
        clear_button.clicked.connect(self.clear)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(clear_button)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(MAX_LINES)
        self.text.setPlaceholderText(placeholder)
        # Small by default so the form keeps its room; drag the divider to see more
        self.text.setMinimumHeight(self.text.fontMetrics().lineSpacing() * 3 + 12)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(4)
        layout.addLayout(header)
        layout.addWidget(self.text)

        _get_bridge().record.connect(self._on_record)
        theme.on_mode_change(self, self._redraw)

    # --- public API -------------------------------------------------------------------

    def start_run(self, worker, name: str) -> None:
        """Show the lines logged by this worker from now on."""
        worker.started_in_thread.connect(self._set_thread)
        worker.ended_in_thread.connect(self._end_thread)
        self._add("muted", f"{datetime.now():%H:%M:%S}  —— {name} ——")

    def clear(self) -> None:
        self._lines.clear()
        self.text.clear()

    # --- lines ------------------------------------------------------------------------

    def _set_thread(self, thread_id: int) -> None:
        self._thread_id = thread_id

    def _end_thread(self, thread_id: int) -> None:
        if self._thread_id == thread_id:
            self._thread_id = None

    def _on_record(self, record: logging.LogRecord) -> None:
        if self._thread_id is None or record.thread != self._thread_id:
            return
        message = record.getMessage()
        if record.exc_info and record.exc_info[1] is not None:
            message = f"{message}: {record.exc_info[1]}"
        if record.levelno >= logging.ERROR:
            tone, prefix = "error", "ERROR  "
        elif record.levelno >= logging.WARNING:
            tone, prefix = "warn", "WARNING  "
        else:
            tone, prefix = "", ""
        time = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
        self._add(tone, f"{time}  {prefix}{message}")

    def _add(self, tone: str, text: str) -> None:
        self._lines.append((tone, text))
        del self._lines[:-MAX_LINES]
        self.text.appendHtml(self._html(tone, text))
        bar = self.text.verticalScrollBar()
        bar.setValue(bar.maximum())

    @staticmethod
    def _html(tone: str, text: str) -> str:
        escaped = html.escape(text)
        if not tone:
            return f"<span>{escaped}</span>"
        return f'<span style="color: {theme.tone(tone)};">{escaped}</span>'

    def _redraw(self) -> None:
        self.text.clear()
        for tone, text in self._lines:
            self.text.appendHtml(self._html(tone, text))
