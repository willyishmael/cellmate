"""The parts each log line carries for the Log panel. The message itself, as the log file
shows it, is unchanged; the other tests check the messages."""

import logging
from datetime import datetime

import pytest

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, OPTDRV_OVERTIME, START, edit_workbook
from model.attendance.attendance_comparator import AttendanceComparator
from model.attendance.attendance_extractor import AttendanceExtractor
from model.department_check.department_checker import DepartmentChecker
from model.helper.log_parts import of
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime.overtime_extractor import OvertimeExtractor
from model.overtime_optdrv.overtime_optdrv_comparator import OvertimeOptdrvComparator
from model.overtime_optdrv.overtime_optdrv_extractor import OvertimeOptdrvExtractor

# Lines that are plain text in the panel (no parts): none now
PLAIN = ()


@pytest.fixture
def records(caplog):
    caplog.set_level(logging.INFO)
    return lambda: [r for r in caplog.records if r.name.startswith("model.")]


def by_kind(records, kind):
    return [(r.getMessage(), of(r)) for r in records if of(r) and of(r)["kind"] == kind]


def without_parts(records):
    return [r.getMessage() for r in records if not of(r) and not any(p in r.getMessage() for p in PLAIN)]


def test_overtime_extract(workdir, records):
    def edit(wb):
        wb["TMP"]["C12"], wb["TMP"]["D12"] = "OBI-90040326", "KARYAWAN 04"  # KARYAWAN 04 twice in TMP
        # The same name with another ID, across sheets: TMP row 16 and PTM row 9 (ID OBI-90030626)
        wb["TMP"]["C16"], wb["TMP"]["D16"] = "OBI-90030326", "KARYAWAN 05"
        wb["PTM"]["D9"] = "KARYAWAN 05"
    edit_workbook(workdir / "overtime_msc.xlsx", edit)
    OvertimeExtractor().extract(MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"))
    found = records()
    assert without_parts(found) == []

    assert [p for _, p in by_kind(found, "start")] == [{"kind": "start"}] * 2
    assert [p for _, p in by_kind(found, "sheet")] == [
        {"kind": "sheet", "report": "Overtime report", "sheet": "TMP", "company": "TMP"},
        {"kind": "sheet", "report": "Overtime report", "sheet": "PTM", "company": "PTM"},
    ]
    assert by_kind(found, "rows")[0][1]["text"] == "9 to 23 · 15 rows · 6 employee blocks"

    rows = {(p["sheet"], p["rows"], p["text"][:20]): (m, p) for m, p in by_kind(found, "row")}
    message, p = rows[("PTM", "Row 27", "finish (I) is empty")]
    assert p == {"kind": "row", "sheet": "PTM", "rows": "Row 27", "id": "OBI-91120325", "name": "KARYAWAN 12",
                 "date": "2026-12-05", "text": "finish (I) is empty"}
    assert message == f'Overtime report (sheet "PTM"), row 27, OBI-91120325 KARYAWAN 12, 2026-12-05: {p["text"]}'

    _, p = rows[("PTM", "Row 30", "date 2026-12-26 is o")]
    assert (p["id"], p["date"]) == ("OBI-91130625", "")  # the date isn't in the period, so it's in the text

    _, p = rows[("TMP", "Rows 9, 12", "has two blocks. Thei")]
    assert (p["id"], p["name"]) == ("OBI-90040326", "KARYAWAN 04")

    across = [p for _, p in by_kind(found, "row") if p["sheet"] == "PTM" and p["rows"] == "Row 9"]
    assert across == [{"kind": "row", "sheet": "PTM", "rows": "Row 9", "id": "", "name": "KARYAWAN 05", "date": "",
                       "text": 'has ID OBI-90030326 in one and OBI-90030626 in the other. '
                               '(The other block is in sheet "TMP", row 16.)'}]

    saved = by_kind(found, "saved")
    assert [p["path"].rsplit("/", 1)[-1] for _, p in saved] == [
        "2026-11-26 to 2026-12-25 MSC PTM Overtime .xlsx", "2026-11-26 to 2026-12-25 MSC TMP Overtime .xlsx"]
    assert [p for _, p in by_kind(found, "no_data")] == [
        {"kind": "no_data", "company": "PM", "text": "no data from 2026-11-26 to 2026-12-25, so no file was saved"}]


def test_row_check_message_is_where_then_text(workdir, records):
    """For every overtime row and totals warning, the log file's sentence is the place, then the panel's text."""
    OvertimeComparator().compare(MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"),
                                 str(workdir / "hris_overtime.xlsx"))
    found = by_kind(records(), "row")
    assert len(found) == 5 + 9  # row checks, then totals against HRIS
    for message, p in found:
        assert message.startswith(f'Overtime report (sheet "{p["sheet"]}"), row {p["rows"][4:]}, {p["id"]} {p["name"]}')
        assert message.endswith(f': {p["text"]}')


def test_attendance(workdir, records):
    edit_workbook(workdir / "attendance_msc.xlsx", lambda wb: wb["MSC"].cell(4, 7, datetime(2025, 11, 27)))
    AttendanceExtractor().extract(MSC_ATTENDANCE, START, END, str(workdir / "attendance_msc.xlsx"))
    found = records()
    assert without_parts(found) == []
    assert [p["report"] for _, p in by_kind(found, "sheet")] == ["Attendance report"]
    assert by_kind(found, "rows")[0][1]["text"] == (
        "5 to 22 · 18 rows · 17 employees, 1 ignored · columns 6 to 35")
    [(_, p)] = by_kind(found, "row")
    assert p == {"kind": "row", "sheet": "MSC", "rows": "Cell G4", "id": "", "name": "", "date": "",
                 "text": "date row: 2025-11-27 is not the next day (expected 2026-11-27)"}


def test_compares_and_optdrv(workdir, records):
    AttendanceComparator().compare(MSC_ATTENDANCE, START, END, str(workdir / "attendance_msc.xlsx"),
                                   str(workdir / "hris_attendance.xlsx"))
    OvertimeOptdrvExtractor().extract(OPTDRV_OVERTIME, START, END, str(workdir / "overtime_optdrv.xlsx"))
    OvertimeOptdrvComparator().compare(OPTDRV_OVERTIME, START, END, str(workdir / "overtime_optdrv.xlsx"),
                                       str(workdir / "hris_overtime_optdrv.xlsx"))
    found = records()
    assert without_parts(found) == []
    assert [p["report"] for _, p in by_kind(found, "sheet")] == [
        "Attendance report", "HRIS export",                    # Attendance Compare
        "OPTDRV Overtime report", "OPTDRV Overtime report",   # OPTDRV Extract: REKAP DRV and REKAP OPR
        "OPTDRV Overtime report", "OPTDRV Overtime report", "HRIS export"]  # OPTDRV Compare


def test_department_check(workdir, records):
    def edit(wb):
        ws = wb.active
        [col] = [c for c in range(8, ws.max_column + 1) if ws.cell(1, c).value == "02-Dec-2026"]
        ws.cell(2, col, "abc")
    edit_workbook(workdir / "hris_overtime.xlsx", edit)
    DepartmentChecker().check(MSC_ATTENDANCE, MSC_OVERTIME, None, START, END, str(workdir / "attendance_msc.xlsx"),
                              str(workdir / "overtime_msc.xlsx"), None, str(workdir / "hris_overtime.xlsx"))
    found = records()
    assert without_parts(found) == []
    # PM is ticked with no PM sheet: about the whole Overtime report, not one sheet
    assert by_kind(found, "report") == [(
        "Overtime report: PM is ticked, but none of the sheets read (TMP, PTM) is a PM sheet. "
        "The company comes from the sheet name.", {"kind": "report"})]
    assert [p for _, p in by_kind(found, "result")] == [
        {"kind": "result", "label": "Overtime not in reports", "value": "2 day(s)"}]
    [(_, p)] = [x for x in by_kind(found, "row") if x[1]["sheet"] == "Rekap Lembur"]
    assert (p["rows"], p["date"], p["text"]) == ("Row 2", "2026-12-02", '"abc" in column 14 is not a number; skipped')



def test_a_sheet_name_not_found_is_about_the_whole_report(workdir, records):
    settings = {**MSC_OVERTIME, "sheet_names": "TMP, PTM, NOV", "company_codes": {"PM": False, "PTM": True, "TMP": True}}
    OvertimeExtractor().extract(settings, START, END, str(workdir / "overtime_msc.xlsx"))
    assert by_kind(records(), "report") == [(
        'Overtime report: sheet "NOV" from Sheet Names isn\'t in the workbook. Its sheets: "PTM", "TMP".',
        {"kind": "report"})]


class Fails:
    """An extractor, comparator or checker whose every call raises."""

    def __getattr__(self, name):
        def fail(*args, **kwargs):
            raise ValueError("The HRIS export has no column for 2026-12-31.")
        return fail


def view_model_runs():
    from view_model.attendance_view_model import AttendanceViewModel
    from view_model.department_check_view_model import DepartmentCheckViewModel
    from view_model.overtime_optdrv_view_model import OvertimeOptDrvViewModel
    from view_model.overtime_view_model import OvertimeViewModel
    run = (START, END, "report.xlsx")
    for vm in (AttendanceViewModel, OvertimeViewModel, OvertimeOptDrvViewModel):
        name = vm.__name__
        method = "attendance" if vm is AttendanceViewModel else "overtime"
        yield f"{name} Extract", lambda vm=vm, m=method: getattr(vm(Fails(), Fails()), f"extract_{m}")({}, *run)
        yield f"{name} Compare", lambda vm=vm, m=method: getattr(vm(Fails(), Fails()), f"compare_{m}")(
            {}, *run, "hris.xlsx")
    yield "Department Check", lambda: DepartmentCheckViewModel(Fails()).check_department(
        {}, {}, None, *run, "overtime.xlsx", None, "hris.xlsx", {})


@pytest.mark.parametrize("name, run", list(view_model_runs()), ids=lambda x: x if isinstance(x, str) else "")
def test_a_run_that_stops_says_so(name, run, caplog):
    caplog.set_level(logging.INFO)
    assert not run().success
    [line] = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert of(line) == {"kind": "stop"}
    assert str(line.exc_info[1]) == "The HRIS export has no column for 2026-12-31."


def test_a_job_that_raises_stops_the_worker(qapp, caplog):
    from ui.widget.worker import Worker
    caplog.set_level(logging.INFO)
    Worker(Fails().extract).run()  # on this thread
    [line] = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert (line.getMessage(), of(line)) == ("Background job failed", {"kind": "stop"})
