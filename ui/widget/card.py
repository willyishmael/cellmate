"""Cards for the Templates and Settings tabs: rounded panels, headings, chips and badges.

`apply_card_style(page)` styles everything inside the page and keeps it right after
each light/dark switch. The pieces only set object names; the page's style sheet
draws them.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from ui.widget import theme
from ui.widget.settings_form_style import FIELD_HEIGHT

NARROW_WIDTH = 900  # below this a page shows one column (half a 1680 px screen is about 840)
PAGE_MARGINS = (8, 14, 8, 8)  # left, top, right, bottom: the space between a tab's edge and its cards

_OBJECT_NAME = "CardPage"


def _rgba(alpha: float) -> str:
    """The text colour at the given opacity, so it suits light and dark mode."""
    from PySide6.QtGui import QPalette
    from PySide6.QtWidgets import QApplication
    c = QApplication.palette().color(QPalette.WindowText)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha})"


def _style_sheet() -> str:
    dark = theme.is_dark()
    border = _rgba(0.16 if dark else 0.12)
    field_border = _rgba(0.28 if dark else 0.22)
    subtle = _rgba(0.05)
    card_bg = "#262626" if dark else "#ffffff"
    button_bg = "#3a3a3a" if dark else "#ffffff"
    text = theme.text()
    accent = QColor(theme.accent())
    p = f"#{_OBJECT_NAME}"
    return f"""
    {p} QFrame#Card {{ background: {card_bg}; border: 1px solid {border}; border-radius: 10px; }}
    {p} QFrame#Card QLabel, {p} QFrame#Card QRadioButton {{ background: transparent; }}
    {p} QFrame#CardLine {{ background: {border}; border: none; }}
    {p} QLabel#PageTitle {{ font-size: 20px; font-weight: 700; }}
    {p} QLabel#CardTitle {{ font-size: 15px; font-weight: 700; }}
    {p} QLabel#Muted {{ color: {theme.muted()}; }}
    {p} QLabel#Section {{ color: {theme.muted()}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}
    {p} QLabel#Value {{ font-weight: 600; }}
    {p} QLabel#Chip {{ background: {subtle}; border: 1px solid {border}; border-radius: 10px; padding: 2px 10px; }}
    {p} QLabel#Mono {{
        font-family: Menlo, Consolas, monospace; font-size: 12px;
        background: {subtle}; border: 1px solid {border}; border-radius: 6px; padding: 6px 8px;
    }}
    {p} QRadioButton {{ font-weight: 600; }}
    {p} QLineEdit {{
        background: {"#2b2b2b" if dark else "#ffffff"}; color: {text};
        border: 1px solid {field_border}; border-radius: 6px; padding: 0 8px;
        min-height: {FIELD_HEIGHT - 2}px;
    }}
    {p} QPushButton {{
        background: {button_bg}; color: {text};
        border: 1px solid {field_border}; border-radius: 6px; padding: 0 14px;
        min-height: {FIELD_HEIGHT - 2}px;
    }}
    {p} QPushButton:hover {{ background: {_rgba(0.08)}; }}
    {p} QPushButton:pressed {{ background: {field_border}; }}
    {p} QPushButton:disabled {{ color: {theme.muted()}; }}
    {p} QPushButton#Danger {{ color: {theme.tone("error")}; }}
    {p} QPushButton#Primary {{
        background: {accent.name()}; color: white; border: none; border-radius: 8px; font-weight: 600;
    }}
    {p} QPushButton#Primary:hover {{ background: {accent.lighter(108).name()}; }}
    {p} QPushButton#Primary:pressed {{ background: {accent.darker(115).name()}; }}
    {p} QScrollArea, {p} QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
    {p} QTreeWidget {{ background: transparent; border: none; outline: none; show-decoration-selected: 0; }}
    {p} QTreeWidget::item {{ padding: 5px 4px; border-radius: 6px; }}
    {p} QTreeWidget::item:hover {{ background: {subtle}; }}
    {p} QTreeWidget::item:selected {{ background: {_rgba(0.10)}; color: {text}; }}
    {p} QTreeWidget::branch, {p} QTreeWidget::branch:selected {{ background: transparent; }}
    """


def apply_card_style(page: QWidget) -> None:
    """Draw the cards and controls inside page, now and after each light/dark switch."""
    page.setObjectName(_OBJECT_NAME)
    page.setStyleSheet(_style_sheet())
    theme.on_mode_change(page, lambda: page.setStyleSheet(_style_sheet()))


def label(text: str, kind: str | None = None, wrap: bool = False) -> QLabel:
    """A label drawn as kind: "PageTitle", "CardTitle", "Muted", "Section", "Value", "Chip" or "Mono"."""
    w = QLabel(text)
    if kind:
        w.setObjectName(kind)
    w.setWordWrap(wrap)
    return w


class Card(QFrame):
    """A rounded panel with an optional title and hint. Add content to `body`."""

    def __init__(self, title: str = "", hint: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(18, 16, 18, 16)
        self.body.setSpacing(10)
        if title:
            self.body.addWidget(label(title, "CardTitle"))
        if hint:
            self.body.addWidget(label(hint, "Muted", wrap=True))


def line() -> QFrame:
    """A thin divider inside a card."""
    f = QFrame()
    f.setObjectName("CardLine")
    f.setFixedHeight(1)
    return f


class PathLabel(QLabel):
    """A file or folder path in a box, shortened in the middle to fit. The full path is in its tooltip."""

    def __init__(self, path: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("Mono")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setMinimumWidth(120)
        self._path = ""
        self.set_path(path)

    def set_path(self, path: str) -> None:
        self._path = path
        self.setToolTip(path)
        self._elide()

    def path(self) -> str:
        return self._path

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        room = self.contentsRect().width()
        self.setText(self.fontMetrics().elidedText(self._path, Qt.ElideMiddle, max(room, 40)))


class ChipRow(QWidget):
    """Values as chips, wrapping onto more lines when the row is too narrow."""

    def __init__(self, values: list[str], parent=None):
        super().__init__(parent)
        self._chips = [label(v, "Chip") for v in values]
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(6)
        self._grid.setVerticalSpacing(6)
        self._width = None
        self._place(10_000)

    def _place(self, width: int) -> None:
        for chip in self._chips:
            self._grid.removeWidget(chip)
        row = col = used = 0
        for chip in self._chips:
            w = chip.sizeHint().width()
            if col and used + w > width:
                row, col, used = row + 1, 0, 0
            self._grid.addWidget(chip, row, col, Qt.AlignLeft)
            used += w + 6
            col += 1
        for c in range(self._grid.columnCount()):
            self._grid.setColumnStretch(c, 0)
        self._grid.setColumnStretch(self._grid.columnCount(), 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != self._width:
            self._width = event.size().width()
            self._place(self._width)


class Badge(QLabel):
    """A small rounded label in one colour: a tone from theme.tone ("ok", "warn", ...)
    or a (light, dark) pair of colours. Keeps its colour right after light/dark switches."""

    def __init__(self, text: str = "", colour: str | tuple[str, str] = "muted", parent=None):
        super().__init__(text, parent)
        self._colour = colour
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._restyle()
        theme.on_mode_change(self, self._restyle)

    def set_badge(self, text: str, colour: str | tuple[str, str]) -> None:
        self.setText(text)
        self._colour = colour
        self._restyle()

    def _restyle(self) -> None:
        if isinstance(self._colour, tuple):
            c = self._colour[1] if theme.is_dark() else self._colour[0]
        else:
            c = theme.tone(self._colour)
        self.setStyleSheet(
            f"color: {c}; border: 1px solid {c}; border-radius: 8px; padding: 2px 9px;"
            " font-size: 11px; font-weight: 700; background: transparent;"
        )


class Columns(QWidget):
    """Two columns of cards when wide, one column (left then right) when narrow.

    Switches as the window is resized. Sits in a scroll area so a short window can scroll.
    """

    def __init__(self, left: list[QWidget], right: list[QWidget], parent=None):
        super().__init__(parent)
        self._left, self._right = left, right
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(16)
        self.narrow = None
        self._place(False)

    def _place(self, narrow: bool) -> None:
        if narrow == self.narrow:
            return
        self.narrow = narrow
        for w in self._left + self._right:
            self._grid.removeWidget(w)
        for r in range(self._grid.rowCount()):
            self._grid.setRowStretch(r, 0)
        if narrow:
            for r, w in enumerate(self._left + self._right):
                self._grid.addWidget(w, r, 0, Qt.AlignTop)
            self._grid.setRowStretch(len(self._left) + len(self._right), 1)
            self._grid.setColumnStretch(1, 0)
        else:
            for r, w in enumerate(self._left):
                self._grid.addWidget(w, r, 0, Qt.AlignTop)
            for r, w in enumerate(self._right):
                self._grid.addWidget(w, r, 1, Qt.AlignTop)
            self._grid.setRowStretch(max(len(self._left), len(self._right)), 1)
            self._grid.setColumnStretch(0, 1)
            self._grid.setColumnStretch(1, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place(event.size().width() < NARROW_WIDTH)


def scroll(widget: QWidget) -> QScrollArea:
    """widget in a frameless scroll area that only scrolls up and down."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setWidget(widget)
    return area


def page_header(title: str, subtitle: str) -> tuple[QHBoxLayout, QVBoxLayout]:
    """A page title with a grey subtitle under it. Returns the row (add buttons on the right) and the title column."""
    row = QHBoxLayout()
    titles = QVBoxLayout()
    titles.setSpacing(2)
    titles.addWidget(label(title, "PageTitle"))
    titles.addWidget(label(subtitle, "Muted", wrap=True))
    row.addLayout(titles, 1)
    return row, titles
