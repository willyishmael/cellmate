"""Text colours that stay readable in both light and dark mode."""

from typing import Callable

from PySide6.QtCore import QTimer
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QWidget

# tone -> (light mode, dark mode)
_TONES = {
    "info": ("#0a64d6", "#5aa9ff"),
    "ok": ("#2e7d32", "#66bb6a"),
    "warn": ("#d97706", "#ffa94d"),
    "ahead": ("#a68b00", "#e6c84f"),
    "error": ("#c62828", "#ff6b6b"),
}


# Colours come from the app's palette: a widget whose own style sheet sets a colour
# stops following light/dark switches, so its palette can't be trusted.


def is_dark() -> bool:
    return QApplication.palette().color(QPalette.Window).lightness() < 128


def text() -> str:
    """The normal text colour."""
    return QApplication.palette().color(QPalette.WindowText).name()


def muted() -> str:
    """Grey text: the normal text colour, partly see-through, so it suits either mode."""
    c = QApplication.palette().color(QPalette.WindowText)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, 0.55)"


def line() -> str:
    """The grey of input field borders, also used for the file drop boxes."""
    c = QApplication.palette().color(QPalette.WindowText)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {0.28 if is_dark() else 0.22})"


def accent() -> str:
    """The system accent colour (e.g. red), as when the window is active."""
    return QApplication.palette().color(QPalette.Active, QPalette.Accent).name()


def tone(name: str) -> str:
    """A status colour: "info", "ok", "warn", "ahead", "error" or "muted"."""
    if name == "muted":
        return muted()
    light, dark = _TONES[name]
    return dark if is_dark() else light


def on_mode_change(widget: QWidget, slot: Callable[[], None]) -> None:
    """Call slot after the app switches between light and dark mode.

    The signal comes before the palette updates, so a short timer waits for it.
    The timer belongs to the widget, so the link goes away with the widget.
    """
    timer = QTimer(widget)
    timer.setSingleShot(True)
    timer.setInterval(50)
    timer.timeout.connect(slot)
    QApplication.styleHints().colorSchemeChanged.connect(timer.start)
