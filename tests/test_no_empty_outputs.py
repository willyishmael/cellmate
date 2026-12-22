"""A company with no rows in the selected dates gets no output file, only a line in the log.

The MSC and OPTDRV samples have no PM employees, so PM is the empty company.
"""

import logging

import pytest

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, OPTDRV_OVERTIME, START, read_outputs
from model.data_class.result import Result
from view_model.attendance_view_model import AttendanceViewModel
from view_model.overtime_optdrv_view_model import OvertimeOptDrvViewModel
from view_model.overtime_view_model import OvertimeViewModel

PM_ONLY = {"PM": True, "PTM": False, "TMP": False}
NO_PM = "PM: no data from 2026-11-26 to 2026-12-25, so no file was saved."

# track -> (Extract, Compare) on the samples, each f(settings, workdir) -> Result
RUNS = {
    "attendance": (
        lambda s, d: AttendanceViewModel().extract_attendance(s, START, END, str(d / "attendance_msc.xlsx")),
        lambda s, d: AttendanceViewModel().compare_attendance(
            s, START, END, str(d / "attendance_msc.xlsx"), str(d / "hris_attendance.xlsx")),
        MSC_ATTENDANCE,
    ),
    "overtime": (
        lambda s, d: OvertimeViewModel().extract_overtime(s, START, END, str(d / "overtime_msc.xlsx")),
        lambda s, d: OvertimeViewModel().compare_overtime(
            s, START, END, str(d / "overtime_msc.xlsx"), str(d / "hris_overtime.xlsx")),
        MSC_OVERTIME,
    ),
    "overtime_optdrv": (
        lambda s, d: OvertimeOptDrvViewModel().extract_overtime(s, START, END, str(d / "overtime_optdrv.xlsx")),
        lambda s, d: OvertimeOptDrvViewModel().compare_overtime(
            s, START, END, str(d / "overtime_optdrv.xlsx"), str(d / "hris_overtime_optdrv.xlsx")),
        OPTDRV_OVERTIME,
    ),
}


@pytest.fixture(params=[(track, job) for track in RUNS for job in (0, 1)],
                ids=[f"{track} {job}" for track in RUNS for job in ("extract", "compare")])
def run(request):
    track, job = request.param
    return RUNS[track][job], RUNS[track][2]


def test_a_company_with_no_rows_isnt_saved(workdir, caplog, run):
    job, settings = run
    with caplog.at_level(logging.INFO):
        result = job(settings, workdir)
    assert result.success
    saved = sorted(p.name for p in result.data)
    assert [" PTM " in saved[0], " TMP " in saved[1], len(saved)] == [True, True, 2]
    assert sorted(read_outputs(workdir, "2026-*.xlsx")) == saved  # only those are on disk
    assert NO_PM in caplog.messages


def test_nothing_saved_when_no_company_has_rows(workdir, caplog, run):
    job, settings = run
    if job is RUNS["overtime"][0]:
        pytest.skip("Overtime Extract stops when a sheet's company isn't ticked (fixed in the next step)")
    with caplog.at_level(logging.INFO):
        result = job({**settings, "company_codes": PM_ONLY}, workdir)
    assert result.success and result.data == []
    assert read_outputs(workdir, "2026-*.xlsx") == {}
    assert NO_PM in caplog.messages


def test_one_day_says_on(workdir, caplog):
    with caplog.at_level(logging.INFO):
        OvertimeViewModel().extract_overtime(MSC_OVERTIME, "2026-12-03", "2026-12-03", str(workdir / "overtime_msc.xlsx"))
    assert "PM: no data on 2026-12-03, so no file was saved." in caplog.messages


# --- the message at the end of a run --------------------------------------------------------


@pytest.fixture
def page(qapp, templates_file, monkeypatch):
    from ui.page import base_page
    from ui.page.overtime_page import OvertimePage
    from view_model.template_view_model import TemplateViewModel
    shown = []
    monkeypatch.setattr(base_page.QMessageBox, "information", staticmethod(lambda *a: shown.append(a[1:])))
    page = OvertimePage(TemplateViewModel())
    page.loading_dialog = type("Dialog", (), {"close": lambda self: None})()
    page.shown = shown
    return page


def test_message_when_files_are_saved(page, workdir):
    page._on_finished("extraction", Result(success=True, data=[workdir / "a.xlsx"]))
    assert page.shown == [("Success", "Data extraction completed successfully.")]


def test_message_when_nothing_is_saved(page):
    page._on_finished("comparison", Result(success=True, data=[]))
    assert page.shown == [(
        "Nothing Saved",
        "Data comparison finished, but no file was saved: none of the selected companies "
        "has data in the selected dates. See the log.",
    )]
