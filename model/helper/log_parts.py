"""The parts of a log line, for the Log panel's layout: headings, indented lines and columns.

The message stays a full sentence, as the log file shows it. The parts ride along on the record:

    logger.warning(message, extra=parts("row", sheet="PTM", rows="Row 21", id=..., text=...))

The panel reads them with of(record). A line without parts shows as plain text.

Kinds and their fields:
- "start": a run's opening lines (the file and the period). The panel's run heading shows
  those already, so it leaves these out.
- "sheet": a sheet being read. report ("Overtime report"), sheet, company (or "").
- "rows": the rows read from the sheet above. text ("9 to 23 · 15 rows · ...").
- "row": a warning about one place in a sheet. sheet, rows ("Row 21", "Rows 9, 12", "Cell G4"),
  id, name, date (each "" when there is none) and text (what's wrong).
- "saved": a file saved. path.
- "no_data": a company with no file saved. company, text.
- "result": what a run found. label, value.
- "report": a warning about a whole report, not one of its sheets (e.g. a ticked company with
  no sheet). No fields: the panel shows the message, in line with the sheet headings.
- "cancelled": the run was cancelled: its last line in the panel. No fields.
- "stop": the run stopped (the error comes with the record). Other errors, such as a save
  that worked on a second try, show as warnings.
"""

ATTR = "cellmate"


def parts(kind: str, **fields) -> dict:
    """The extra= argument of a logging call."""
    return {ATTR: {"kind": kind, **fields}}


def of(record) -> dict | None:
    """A log record's parts, or None."""
    return getattr(record, ATTR, None)
