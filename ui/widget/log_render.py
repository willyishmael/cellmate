"""The Log panel's lines, as one HTML table without lines: headings, indented lines and columns.

No Qt here, so it can be tested on its own. The panel feeds it log records (as level, parts,
message) and draws html(colours) in a rich text view.

Columns: two indents, then the lead (a label, or "▲ Row 21"), employee ID, name, date and the
text, which takes the rest of the width and wraps inside its column.
"""

import html
from pathlib import Path

WIDTHS = (14, 14, 86, 100, 104, 80)  # px; the text column takes the rest
MAX_ENTRIES = 2000

INFO, WARNING, ERROR = "info", "warning", "error"


class LogDocument:
    def __init__(self, max_entries: int = MAX_ENTRIES):
        self.max_entries = max_entries
        self.entries: list[dict] = []
        self._new_run_state()

    def _new_run_state(self) -> None:
        self.saved = 0
        self.warnings = 0
        self.folder: str | None = None
        self.section: str | None = None  # "Saved" or "Result" once its heading is out
        self.last_row: tuple | None = None

    def clear(self) -> None:
        self.entries.clear()
        self._new_run_state()

    # --- feeding ----------------------------------------------------------------------

    def start_run(self, title: str, time: str, details: str = "") -> None:
        if self.entries:
            self._add({"type": "gap"})
        self._new_run_state()
        self._add({"type": "run", "title": title, "time": time})
        if details:
            self._add({"type": "details", "text": details})

    def add(self, level: str, parts: dict | None, message: str, error_text: str = "") -> None:
        """One log record. parts: its fields from model.helper.log_parts, or None."""
        kind = parts["kind"] if parts else None
        if level == ERROR and kind != "stop":
            # The run went on (e.g. a save that worked on a second try): a warning to check
            level = WARNING
            message = f"{message}: {error_text}" if error_text else message
        if level == WARNING:
            self.warnings += 1
        if kind == "stop":
            self._section(None)
            self._add({"type": "error", "text": " ".join((error_text or message).split())})
        elif kind == "start":
            return
        elif kind == "cancelled":  # the run's last line; end_run isn't called
            self._section(None)
            self._add({"type": "done", "text": message, "outcome": "muted"})
        elif kind == "sheet":
            self._section(None)
            title = f"{parts['report']} · sheet {parts['sheet']}"
            note = f"company {parts['company']}" if parts.get("company") else ""
            self._add({"type": "heading", "text": title, "note": note})
        elif kind == "rows":
            self._add({"type": "kv", "label": "Rows read", "value": parts["text"]})
        elif kind == "row":
            key = tuple(parts.get(k, "") for k in ("sheet", "rows", "id", "name", "date"))
            again = key == self.last_row
            self.last_row = key
            self._add({"type": "row", "level": level, "again": again, "lead": parts["rows"], "id": parts["id"],
                       "name": parts["name"], "date": parts["date"], "text": parts["text"]})
            return
        elif kind == "saved":
            self._saved_section(parts["path"])
            self.saved += 1
            self._add({"type": "saved", "level": level, "name": Path(parts["path"]).name,
                       "note": parts.get("note", "")})
        elif kind == "no_data":
            self._section("Saved")
            self._add({"type": "kv", "label": "Not saved", "value": f"{parts['company']}: {parts['text']}"})
        elif kind == "result":
            self._section("Result")
            self._add({"type": "result", "label": parts["label"], "value": parts["value"]})
        elif kind == "report":
            self._section(None)
            self._add({"type": "report", "level": level, "text": message})
        else:
            self._add({"type": "line", "level": level, "text": message})
        self.last_row = None

    def end_run(self, ok: bool) -> None:
        """The run's last line, e.g. "Done · 3 files saved · 8 warnings to check"."""
        files = f"{self.saved} file{'' if self.saved == 1 else 's'} saved" if self.saved else "nothing saved"
        words = ["Done" if ok else "Stopped", files]
        if self.warnings:
            words.append(f"{self.warnings} warning{'' if self.warnings == 1 else 's'} to check")
        outcome = "error" if not ok else "warn" if self.warnings else "ok"
        self._add({"type": "done", "text": " · ".join(words), "outcome": outcome})
        self.last_row = None

    def _section(self, name: str | None) -> None:
        """Start the run's Saved or Result section (once), or leave it (None)."""
        if name and self.section != name:
            self._add({"type": "heading", "text": name, "note": ""})
            if name == "Saved":
                self.folder = None
        self.section = name

    def _saved_section(self, path: str) -> None:
        self._section("Saved")
        folder = str(Path(path).parent)
        if folder != self.folder:
            self.folder = folder
            self._add({"type": "kv", "label": "Folder", "value": folder})

    def _add(self, entry: dict) -> None:
        self.entries.append(entry)
        del self.entries[:-self.max_entries]

    # --- drawing ----------------------------------------------------------------------

    def html(self, colours: dict[str, str]) -> str:
        """The lines as HTML. colours, as #rrggbb: "muted" (grey labels and details), "run" (blue
        run heading), "warn" (amber ▲), "error" (red ✕) and "ok" (green ✓). Other text keeps the
        view's own colour."""
        rows = "".join(_row(e, colours) for e in self.entries)
        return f'<table width="100%" cellspacing="0" cellpadding="1">{rows}</table>'


def _e(text) -> str:
    return html.escape(str(text))


def _span(text: str, colour: str | None = None, bold: bool = False) -> str:
    style = (f"color:{colour};" if colour else "") + ("font-weight:600;" if bold else "")
    return f'<span style="{style}">{_e(text)}</span>' if style else _e(text)


def _td(content: str = "", col: int | None = None, span: int = 1) -> str:
    width = f' width="{WIDTHS[col]}"' if col is not None and span == 1 and col < len(WIDTHS) else ""
    colspan = f' colspan="{span}"' if span > 1 else ""
    return f"<td{width}{colspan}>{content}</td>"


def _indent(n: int) -> str:
    return "".join(_td("", i) for i in range(n))


def _row(e: dict, c: dict[str, str]) -> str:
    """One entry as a table row. Only the markers are coloured; what they mark keeps the text colour."""
    t = e["type"]
    warn = e.get("level") == WARNING
    if t == "gap":
        return '<tr><td colspan="7" height="8"></td></tr>'
    if t == "run":
        cells = _td(_span(e["title"], c["run"], bold=True) + " " + _span(e["time"], c["muted"]), 0, 7)
    elif t == "details":
        cells = _indent(1) + _td(_span(e["text"], c["muted"]), 1, 6)
    elif t == "heading":
        note = " " + _span(f"· {e['note']}", c["muted"]) if e["note"] else ""
        cells = _indent(1) + _td(_span(e["text"], bold=True) + note, 1, 6)
    elif t == "kv":
        cells = _indent(2) + _td(_span(e["label"], c["muted"]), 2) + _td(_e(e["value"]), 3, 4)
    elif t == "result":
        cells = _indent(2) + _td(_span(e["label"], c["muted"]), 2, 2) + _td(_span(e["value"], bold=True), 4, 3)
    elif t == "row":
        lead = "" if e["again"] else ("▲ " if warn else "") + e["lead"]
        values = ("", "", "") if e["again"] else (e["id"], e["name"], e["date"])
        cells = (_indent(2) + _td(_span(lead, c["warn"] if warn else None), 2)
                 + "".join(_td(_e(v), i) for i, v in zip((3, 4, 5), values))
                 + _td(_e(e["text"]), 6))
    elif t in ("line", "report"):  # a report's line goes in line with the sheet headings
        marker = _span("▲", c["warn"]) + " " if warn else ""
        indent = 1 if t == "report" else 2
        cells = _indent(indent) + _td(marker + _e(e["text"]), indent, 7 - indent)
    elif t == "saved":
        note = ""
        if e["note"]:
            note = " " + (_span("▲", c["warn"]) + " " + _e(e["note"]) if warn else _span(f"({e['note']})", c["muted"]))
        cells = _indent(2) + _td(_span("✓ Saved", c["ok"]), 2) + _td(_e(e["name"]) + note, 3, 4)
    elif t == "error":
        cells = _indent(2) + _td(_span("✕ Stopped", c["error"]), 2) + _td(_e(e["text"]), 3, 4)
    elif t == "done":
        cells = _indent(1) + _td(_span(e["text"], c[e["outcome"]], bold=True), 1, 6)
    else:
        return ""
    return f"<tr>{cells}</tr>"
