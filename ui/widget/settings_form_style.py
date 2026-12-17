"""The look of the settings form: one height and a drawn border for its controls.

macOS ignores the height of its own dropdowns and date pickers, so the settings
form draws these controls itself. The rest of the app keeps the native look.
"""

from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QWidget

from model.helper.app_data import resource_path
from ui.widget import theme

FIELD_HEIGHT = 34  # template dropdown, Save, New, Period, dates and number boxes

_OBJECT_NAME = "SettingsForm"


def _style_sheet() -> str:
    pal = QApplication.palette()
    dark = theme.is_dark()
    t = pal.color(QPalette.WindowText)
    border = f"rgba({t.red()}, {t.green()}, {t.blue()}, {0.28 if dark else 0.22})"
    hover = f"rgba({t.red()}, {t.green()}, {t.blue()}, 0.08)"
    text = pal.color(QPalette.Text).name()
    accent = pal.color(QPalette.Highlight).name()
    field_bg = "#2b2b2b" if dark else "#ffffff"
    button_bg = "#3a3a3a" if dark else "#ffffff"
    # Forward slashes: a style sheet url() doesn't accept Windows backslashes
    arrow = resource_path(f"data/arrow_{'dark' if dark else 'light'}.svg").as_posix()
    f = f"#{_OBJECT_NAME}"
    fields = ", ".join(f"{f} {w}" for w in ("QComboBox", "QDateEdit", "QLineEdit", "QTextEdit"))
    focused = ", ".join(f"{f} {w}:focus" for w in ("QComboBox", "QDateEdit", "QLineEdit", "QTextEdit"))
    return f"""
    {fields} {{
        background: {field_bg}; color: {text};
        border: 1px solid {border}; border-radius: 6px; padding: 0 8px;
    }}
    {f} QTextEdit {{ padding: 4px; }}
    {focused} {{ border: 1px solid {accent}; }}
    {f} QComboBox::drop-down, {f} QDateEdit::drop-down {{
        width: 26px; border: none; subcontrol-origin: padding; subcontrol-position: center right;
    }}
    {f} QComboBox::down-arrow, {f} QDateEdit::down-arrow {{
        image: url("{arrow}"); width: 12px; height: 8px;
    }}
    {f} QPushButton {{
        background: {button_bg}; color: {text};
        border: 1px solid {border}; border-radius: 6px; padding: 0 14px;
    }}
    {f} QPushButton:hover {{ background: {hover}; }}
    {f} QPushButton:pressed {{ background: {border}; }}
    """


def apply_settings_form_style(widget: QWidget) -> None:
    """Draw the controls inside widget in the settings form look, now and after each light/dark switch."""
    widget.setObjectName(_OBJECT_NAME)
    widget.setStyleSheet(_style_sheet())
    theme.on_mode_change(widget, lambda: widget.setStyleSheet(_style_sheet()))
