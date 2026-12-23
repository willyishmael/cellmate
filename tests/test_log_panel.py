"""The Log panel: run and sheet headings, indented lines, warning columns, saved files and the
last line. LogDocument is checked on its own (no Qt); the panel with a stand-in worker."""

import logging
import threading

import pytest

from model.helper.log_parts import parts
from ui.widget.log_render import ERROR, INFO, WARNING, LogDocument

COLOURS = {"muted": "#000002", "run": "#000006", "warn": "#000003", "error": "#000004", "ok": "#000005"}


def row(rows="Row 21", id="OBI-1", name="KARYAWAN 08", date="2026-12-03", text="finish (I) is empty",
        sheet="PTM"):
    return parts("row", sheet=sheet, rows=rows, id=id, name=name, date=date, text=text)["cellmate"]


def p(kind, **fields):
    return parts(kind, **fields)["cellmate"]


def kinds(doc):
    return [e["type"] for e in doc.entries]


def test_run_heading_and_details():
    doc = LogDocument()
    doc.start_run("Overtime · Extract", "14:40:26", "overtime_msc.xlsx · 2026-11-26 to 2026-12-25 · template MSC")
    assert doc.entries == [
        {"type": "run", "title": "Overtime · Extract", "time": "14:40:26"},
        {"type": "details", "text": "overtime_msc.xlsx · 2026-11-26 to 2026-12-25 · template MSC"},
    ]


def test_opening_lines_are_hidden():
    doc = LogDocument()
    doc.add(INFO, p("start"), "Overtime Extract started")
    assert doc.entries == []


def test_sheet_heading_and_rows_read():
    doc = LogDocument()
    doc.add(INFO, p("sheet", report="Overtime report", sheet="TMP", company="TMP"), "Overtime report, sheet TMP")
    doc.add(INFO, p("sheet", report="HRIS export", sheet="Rekap Lembur"), "HRIS export, sheet Rekap Lembur")
    doc.add(INFO, p("rows", text="9 to 23 · 15 rows"), "Rows read: 9 to 23")
    assert doc.entries == [
        {"type": "heading", "text": "Overtime report · sheet TMP", "note": "company TMP"},
        {"type": "heading", "text": "HRIS export · sheet Rekap Lembur", "note": ""},
        {"type": "kv", "label": "Rows read", "value": "9 to 23 · 15 rows"},
    ]


def test_more_warnings_on_one_row_leave_its_columns_blank():
    doc = LogDocument()
    doc.add(WARNING, row(text="total in column K is 4, but 3(X2) makes 6"), "a")
    doc.add(WARNING, row(text="shift \"SORE\" isn't one Cellmate knows"), "b")
    doc.add(WARNING, row(date="2026-12-04"), "c")       # same row, other date: its own line
    doc.add(WARNING, None, "a plain warning")            # anything else ends the row
    doc.add(WARNING, row(date="2026-12-04"), "d")
    assert [e.get("again") for e in doc.entries] == [False, True, False, None, False]

    html = doc.html(COLOURS)
    assert html.count("▲ Row 21") == 3
    assert html.count("OBI-1") == 3


def test_saved_files_under_one_heading_with_their_folder():
    doc = LogDocument()
    doc.add(INFO, p("no_data", company="PM", text="no data from 2026-11-26 to 2026-12-25, so no file was saved"), "")
    doc.add(INFO, p("saved", path="/out/a PTM Overtime .xlsx"), "")
    doc.add(INFO, p("saved", path="/out/a TMP Overtime .xlsx", note="2 rows skipped"), "")
    doc.add(INFO, p("saved", path="/elsewhere/b.xlsx"), "")
    assert doc.entries == [
        {"type": "heading", "text": "Saved", "note": ""},
        {"type": "kv", "label": "Not saved",
         "value": "PM: no data from 2026-11-26 to 2026-12-25, so no file was saved"},
        {"type": "kv", "label": "Folder", "value": "/out"},
        {"type": "saved", "level": INFO, "name": "a PTM Overtime .xlsx", "note": ""},
        {"type": "saved", "level": INFO, "name": "a TMP Overtime .xlsx", "note": "2 rows skipped"},
        {"type": "kv", "label": "Folder", "value": "/elsewhere"},
        {"type": "saved", "level": INFO, "name": "b.xlsx", "note": ""},
    ]


def test_a_sheet_heading_ends_the_saved_section():
    doc = LogDocument()
    doc.add(INFO, p("saved", path="/out/a.xlsx"), "")
    doc.add(INFO, p("sheet", report="HRIS export", sheet="Rekap"), "")
    doc.add(INFO, p("saved", path="/out/b.xlsx"), "")
    assert kinds(doc) == ["heading", "kv", "saved", "heading", "heading", "kv", "saved"]
    assert [e["text"] for e in doc.entries if e["type"] == "heading"] == ["Saved", "HRIS export · sheet Rekap", "Saved"]


def test_results_under_one_heading():
    doc = LogDocument()
    doc.add(INFO, p("result", label="Overtime not in reports", value="3 day(s)"), "")
    doc.add(INFO, p("result", label="Hours that differ", value="1 day(s)"), "")
    assert doc.entries == [
        {"type": "heading", "text": "Result", "note": ""},
        {"type": "result", "label": "Overtime not in reports", "value": "3 day(s)"},
        {"type": "result", "label": "Hours that differ", "value": "1 day(s)"},
    ]


def test_a_report_wide_warning_goes_in_line_with_the_sheet_headings():
    doc = LogDocument()
    doc.add(INFO, p("sheet", report="Attendance report", sheet="MSC"), "")
    doc.add(WARNING, row(), "")
    doc.add(INFO, p("saved", path="/out/a.xlsx"), "")
    doc.add(WARNING, p("report"), "Overtime report: PM is ticked, but no sheet was read.")
    doc.add(INFO, p("saved", path="/out/b.xlsx"), "")
    assert doc.entries[5] == {"type": "report", "level": WARNING,
                              "text": "Overtime report: PM is ticked, but no sheet was read."}
    assert [e["text"] for e in doc.entries if e["type"] == "heading"] == ["Attendance report · sheet MSC", "Saved", "Saved"]
    assert doc.warnings == 2
    html = doc.html(COLOURS)
    # One indent cell, like a sheet heading; a plain line has two
    assert ('<tr><td width="14"></td><td colspan="6"><span style="color:#000003;">▲</span> '
            "Overtime report: PM is ticked, but no sheet was read.</td></tr>") in html


def test_a_stop_shows_the_reason_on_one_line():
    doc = LogDocument()
    doc.add(ERROR, p("stop"), "Compare failed", "The HRIS export has no column\n   for 2026-12-31.")
    doc.add(ERROR, p("stop"), "Something failed")
    assert doc.entries == [
        {"type": "error", "text": "The HRIS export has no column for 2026-12-31."},
        {"type": "error", "text": "Something failed"},
    ]
    assert doc.warnings == 0


def test_an_error_the_run_got_past_is_a_warning_to_check():
    doc = LogDocument()
    doc.add(ERROR, None, "Initial save failed for /out/a.xlsx", "[Errno 13] Permission denied")
    doc.add(WARNING, p("saved", path="/out/a.xlsx", note="a copy with values only"), "Saved value-only copy")
    doc.end_run(True)
    assert doc.entries == [
        {"type": "line", "level": WARNING, "text": "Initial save failed for /out/a.xlsx: [Errno 13] Permission denied"},
        {"type": "heading", "text": "Saved", "note": ""},
        {"type": "kv", "label": "Folder", "value": "/out"},
        {"type": "saved", "level": WARNING, "name": "a.xlsx", "note": "a copy with values only"},
        {"type": "done", "text": "Done · 1 file saved · 2 warnings to check", "outcome": "warn"},
    ]


@pytest.mark.parametrize("ok, saved, warnings, text, outcome", [
    (True, 0, 0, "Done · nothing saved", "ok"),
    (True, 1, 1, "Done · 1 file saved · 1 warning to check", "warn"),
    (True, 3, 8, "Done · 3 files saved · 8 warnings to check", "warn"),
    (False, 0, 2, "Stopped · nothing saved · 2 warnings to check", "error"),
    (False, 2, 0, "Stopped · 2 files saved", "error"),
])
def test_last_line(ok, saved, warnings, text, outcome):
    doc = LogDocument()
    for i in range(saved):
        doc.add(INFO, p("saved", path=f"/out/{i}.xlsx"), "")
    for _ in range(warnings):
        doc.add(WARNING, row(), "")
    doc.end_run(ok)
    assert doc.entries[-1] == {"type": "done", "text": text, "outcome": outcome}


def test_each_run_counts_its_own_files_and_warnings():
    doc = LogDocument()
    doc.start_run("Overtime · Extract", "10:00:00")
    doc.add(INFO, p("saved", path="/out/a.xlsx"), "")
    doc.add(WARNING, row(), "")
    doc.end_run(True)
    doc.start_run("Overtime · Compare", "10:01:00")
    doc.add(INFO, p("saved", path="/out/b.xlsx"), "")
    doc.end_run(True)
    assert kinds(doc)[5:9] == ["done", "gap", "run", "heading"]   # a new run starts its Saved again
    assert [e["text"] for e in doc.entries if e["type"] == "done"] == [
        "Done · 1 file saved · 1 warning to check", "Done · 1 file saved"]


def test_oldest_lines_go_first():
    doc = LogDocument(max_entries=5)
    for i in range(12):
        doc.add(INFO, None, f"line {i}")
    assert [e["text"] for e in doc.entries] == [f"line {i}" for i in range(7, 12)]


def test_html_escapes_text_from_the_workbook():
    doc = LogDocument()
    doc.start_run("Overtime · Extract", "10:00:00", "<b>&.xlsx")
    doc.add(WARNING, row(name="A <script>", text="x & y"), "")
    html = doc.html(COLOURS)
    assert "<script>" not in html and "<b>&" not in html
    assert "&lt;b&gt;&amp;.xlsx" in html and "A &lt;script&gt;" in html and "x &amp; y" in html


def test_html_colours_mark_only_the_markers():
    doc = LogDocument()
    doc.start_run("Overtime · Extract", "10:00:00", "overtime_msc.xlsx")
    doc.add(INFO, p("rows", text="9 to 23"), "")
    doc.add(WARNING, row(), "")
    doc.add(WARNING, None, "a plain warning")
    doc.add(INFO, p("saved", path="/out/a.xlsx"), "")
    doc.add(ERROR, p("stop"), "Compare failed", "boom")
    html = doc.html(COLOURS)
    assert 'color:#000006;font-weight:600;">Overtime · Extract</span> <span style="color:#000002;">10:00:00' in html
    assert 'color:#000002;">overtime_msc.xlsx' in html                                   # details grey
    assert 'color:#000002;">Rows read' in html and '>9 to 23</td>' in html             # label grey, value not
    assert 'color:#000003;">▲ Row 21</span>' in html                                  # amber marker
    assert '>OBI-1</td>' in html and '>finish (I) is empty</td>' in html              # text in the text colour
    assert 'color:#000003;">▲</span> a plain warning</td>' in html
    assert 'color:#000005;">✓ Saved</span>' in html and '>a.xlsx</td>' in html
    assert 'color:#000004;">✕ Stopped</span>' in html and '>boom</td>' in html


@pytest.mark.parametrize("ok, warning, colour", [(True, False, "#000005"), (True, True, "#000003"),
                                                  (False, False, "#000004")])
def test_last_line_colour(ok, warning, colour):
    doc = LogDocument()
    if warning:
        doc.add(WARNING, None, "a warning")
    doc.end_run(ok)
    assert f'color:{colour};font-weight:600;">{"Done" if ok else "Stopped"} · nothing saved' in doc.html(COLOURS)


# --- the panel ------------------------------------------------------------------------------


@pytest.fixture
def panel(qapp, caplog):
    from PySide6.QtCore import QObject, Signal

    from ui.widget.log_panel import LogPanel

    class FakeWorker(QObject):
        finished = Signal(object)
        error = Signal(str)
        started_in_thread = Signal(object)
        ended_in_thread = Signal(object)

    caplog.set_level(logging.INFO)
    panel = LogPanel()
    panel.worker = FakeWorker()
    yield panel
    panel.deleteLater()


class Result:
    def __init__(self, success):
        self.success = success


def test_panel_shows_only_its_runs_lines(panel):
    log = logging.getLogger("model.test_log_panel")
    worker = panel.worker
    panel.start_run(worker, "Overtime · Extract", "overtime_msc.xlsx")
    log.info("before the thread starts")
    worker.started_in_thread.emit(threading.get_ident() + 1)   # another thread's run
    log.info("from another thread")
    worker.started_in_thread.emit(threading.get_ident())
    log.warning("Row 21: finish (I) is empty", extra=parts("row", sheet="PTM", rows="Row 21", id="OBI-1",
                                                           name="KARYAWAN 08", date="2026-12-03",
                                                           text="finish (I) is empty"))
    log.info("Saved", extra=parts("saved", path="/out/a.xlsx"))
    worker.finished.emit(Result(True))
    worker.ended_in_thread.emit(threading.get_ident())
    log.info("after the run")

    assert kinds(panel.document) == ["run", "details", "row", "heading", "kv", "saved", "done"]
    assert panel.document.entries[-1]["text"] == "Done · 1 file saved · 1 warning to check"

    panel._redraw()
    shown = panel.text.toPlainText()
    assert "Overtime · Extract" in shown and "finish (I) is empty" in shown
    assert "another thread" not in shown and "after the run" not in shown


def test_panel_stopped_run(panel):
    worker = panel.worker
    panel.start_run(worker, "Overtime · Compare")
    worker.started_in_thread.emit(threading.get_ident())
    try:
        raise ValueError("The HRIS export has no column for 2026-12-31.")
    except ValueError:
        logging.getLogger("view_model.overtime_view_model").exception("Compare failed", extra=parts("stop"))
    worker.error.emit("The HRIS export has no column for 2026-12-31.")

    assert panel.document.entries[-2:] == [
        {"type": "error", "text": "The HRIS export has no column for 2026-12-31."},
        {"type": "done", "text": "Stopped · nothing saved", "outcome": "error"},
    ]


def test_panel_clear(panel):
    panel.start_run(panel.worker, "Overtime · Extract")
    panel._redraw()
    assert panel.text.toPlainText()
    panel.clear()
    assert panel.document.entries == [] and panel.text.toPlainText() == ""


def test_panel_colours(qapp):
    from ui.widget import theme
    from ui.widget.log_panel import colours
    c = colours()
    assert set(c) == set(COLOURS)
    assert c["run"] == ("#5aa9ff" if theme.is_dark() else "#0a64d6")  # blue, whatever the system accent
    assert (c["warn"], c["error"], c["ok"]) == (theme.tone("warn"), theme.tone("error"), theme.tone("ok"))
