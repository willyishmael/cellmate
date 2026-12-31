"""Cancelling a run: nothing is saved, no error is shown, and the next run works as usual."""

import logging
import threading
import time

import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtTest import QTest

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, OPTDRV_OVERTIME, START, read_outputs
from model import base_processor
from model.helper.cancel import CancelToken, RunCancelled, check_cancelled
from model.helper.log_parts import of
from test_no_empty_outputs import RUNS
from test_work_tabs import TABS, last_run, make_page, messages, set_period  # noqa: F401 (messages is a fixture)
from ui.widget.loading_dialog import LoadingDialog
from ui.widget.worker import Worker
from view_model.department_check_view_model import DepartmentCheckViewModel

JOBS = {f"{track} {job}": (lambda d, track=track, i=i: RUNS[track][i](RUNS[track][2], d))
        for track in RUNS for i, job in enumerate(("extract", "compare"))}
JOBS["department check"] = lambda d: DepartmentCheckViewModel().check_department(
    MSC_ATTENDANCE, MSC_OVERTIME, OPTDRV_OVERTIME, START, END, str(d / "attendance_msc.xlsx"),
    str(d / "overtime_msc.xlsx"), str(d / "overtime_optdrv.xlsx"), str(d / "hris_overtime.xlsx"))


class CountingToken(CancelToken):
    """Clicks Cancel by itself at the nth check."""

    def __init__(self, cancel_at=None):
        super().__init__()
        self.cancel_at, self.checks = cancel_at, 0

    def check(self):
        self.checks += 1
        if self.checks == self.cancel_at:
            self._cancelled = True
        super().check()


def run(job, workdir, token):
    """Run a job on this thread, as the Worker does. Returns the signals it sent."""
    worker, sent = Worker(job, workdir), []
    worker._token = token
    worker.finished.connect(lambda result: sent.append("finished" if result.success else result.message))
    worker.cancelled.connect(lambda: sent.append("cancelled"))
    worker.error.connect(lambda message: sent.append(message))
    worker.run()
    return sent


@pytest.mark.parametrize("name", JOBS)
def test_a_cancelled_run_saves_nothing(qapp, workdir, caplog, name):
    caplog.set_level(logging.INFO)
    job = JOBS[name]
    whole = CountingToken()
    assert run(job, workdir, whole) == ["finished"]
    outputs = read_outputs(workdir, "2026-*.xlsx")
    assert outputs and whole.checks > 10  # files, rows, and the last one before saving
    assert whole.cancel() is False  # it went on to saving, when Cancel is off
    for f in workdir.glob("2026-*.xlsx"):
        f.unlink()

    # Before opening, once a file is open, halfway, and just before saving
    for at in (1, 2, whole.checks // 2, whole.checks):
        caplog.clear()
        assert run(job, workdir, CountingToken(cancel_at=at)) == ["cancelled"]
        assert read_outputs(workdir, "2026-*.xlsx") == {}
        assert caplog.messages[-1] == "Cancelled. No file was saved."
        assert of(caplog.records[-1]) == {"kind": "cancelled"}
        assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
        check_cancelled()  # the cancel ended with its run: nothing is raised on this thread

    assert run(job, workdir, CountingToken()) == ["finished"]
    assert read_outputs(workdir, "2026-*.xlsx") == outputs


def test_saving_cant_be_cancelled():
    saving = []
    token = CancelToken(on_saving=lambda: saving.append(True))
    token.begin_saving()
    assert saving and token.cancel() is False
    token.check()  # goes on


def test_a_cancel_before_saving_wins():
    saving = []
    token = CancelToken(on_saving=lambda: saving.append(True))
    assert token.cancel() is True
    with pytest.raises(RunCancelled):
        token.begin_saving()
    assert not saving


# --- the "Processing" window ------------------------------------------------------------------


class FakeWorker(QObject):
    saving = Signal()

    def __init__(self):
        super().__init__()
        self.cancels = 0

    def cancel(self):
        self.cancels += 1
        return True

    def wait(self):
        pass


@pytest.fixture
def dialog(qapp):
    dialog = LoadingDialog("Extracting data...", FakeWorker())
    dialog.show()
    yield dialog
    dialog.finish()
    dialog.deleteLater()


@pytest.mark.parametrize("how", [
    lambda d: d.cancel_button.click(),
    lambda d: QTest.keyClick(d, Qt.Key_Escape),
    lambda d: d.close(),
], ids=["Cancel", "Esc", "close"])
def test_the_window_stays_until_the_run_stops(dialog, how):
    how(dialog)
    how(dialog)  # again, while it's stopping
    assert dialog.worker.cancels == 1
    assert dialog.isVisible() and dialog.label.text() == "Cancelling..."
    assert not dialog.cancel_button.isEnabled()
    dialog.finish()
    assert not dialog.isVisible()


def test_cancel_is_off_while_saving(dialog):
    dialog.worker.saving.emit()
    assert dialog.label.text() == "Saving..." and not dialog.cancel_button.isEnabled()
    QTest.keyClick(dialog, Qt.Key_Escape)
    dialog.close()
    assert dialog.worker.cancels == 0 and dialog.isVisible()


# --- from the pages ---------------------------------------------------------------------------


def work_tab(track, workdir):
    """A work tab, filled in, and its Extract and Compare buttons."""
    name, manual, hris, *_ = TABS[track]
    page = make_page(track)
    dropdown = page.template_bar.template_dropdown
    dropdown.setCurrentIndex(dropdown.findText(name))
    page.manual_slot.set_file(str(workdir / manual))
    page.hris_slot.set_file(str(workdir / hris))
    set_period(page)
    return page, [page.btn_extract, page.btn_compare]


def department_tab(workdir):
    from ui.page.department_check_page import DepartmentCheckPage
    from view_model.template_view_model import TemplateViewModel
    page = DepartmentCheckPage(TemplateViewModel())
    for key in ("attendance", "overtime"):
        page.dropdowns[key].setCurrentIndex(page.dropdowns[key].findText("MSC"))
    page.attendance_slot.set_file(str(workdir / "attendance_msc.xlsx"))
    page.overtime_slot.set_file(str(workdir / "overtime_msc.xlsx"))
    page.hris_slot.set_file(str(workdir / "hris_overtime.xlsx"))
    set_period(page)
    return page, [page.btn_check]


@pytest.mark.parametrize("tab", [*TABS, "department"])
def test_cancel_on_each_tab(qapp, messages, workdir, monkeypatch, caplog, tab):  # noqa: F811
    caplog.set_level(logging.INFO)  # as the app logs; the panel shows what is logged
    page, buttons = department_tab(workdir) if tab == "department" else work_tab(tab, workdir)

    # Opening a workbook waits until the test lets it go on, so Cancel is always in time
    go_on = threading.Event()
    load = base_processor.load_workbook

    def slow_load(*args, **kwargs):
        go_on.wait(30)
        return load(*args, **kwargs)
    monkeypatch.setattr(base_processor, "load_workbook", slow_load)

    def wait_for(done):
        deadline = time.monotonic() + 30
        while not done() and time.monotonic() < deadline:
            qapp.processEvents()
            time.sleep(0.005)
        assert done()

    for button in buttons:
        go_on.clear()
        button.click()
        page.loading_dialog.cancel_button.click()
        qapp.processEvents()
        assert page.loading_dialog.isVisible() and page.loading_dialog.label.text() == "Cancelling..."
        go_on.set()
        wait_for(lambda: not page.loading_dialog.isVisible())
        assert not page.worker.isRunning()
        assert messages == [] and read_outputs(workdir, "2026-*.xlsx") == {}
        assert page.log_panel.document.entries[-1] == {
            "type": "done", "text": "Cancelled. No file was saved.", "outcome": "muted"}

    buttons[0].click()  # the next run works as usual
    wait_for(lambda: messages)
    [(kind, text)] = messages
    assert kind == "information" and "completed successfully" in text
    assert last_run(page)[2] == "Done" and not page.loading_dialog.isVisible()
    assert read_outputs(workdir, "2026-*.xlsx")
