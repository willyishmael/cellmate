"""Sheet Names that aren't in the workbook: a warning when some are missing, a stop when all are."""

import logging

import pytest

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, OPTDRV_OVERTIME, START, read_outputs
from test_no_empty_outputs import RUNS
from view_model.department_check_view_model import DepartmentCheckViewModel

REPORTS = {
    "attendance": ("Attendance report", '"MSC"'),
    "overtime": ("Overtime report", '"PTM", "TMP"'),
    "overtime_optdrv": ("OPTDRV Overtime report", '"REKAP OPR", "REKAP DRV"'),
}


def department_check(workdir, **sheet_names):
    """The Department Check with every report, some with other Sheet Names."""
    settings = {"attendance": MSC_ATTENDANCE, "overtime": MSC_OVERTIME, "overtime_optdrv": OPTDRV_OVERTIME}
    for track, names in sheet_names.items():
        settings[track] = {**settings[track], "sheet_names": names}
    return DepartmentCheckViewModel().check_department(
        *settings.values(), START, END, str(workdir / "attendance_msc.xlsx"), str(workdir / "overtime_msc.xlsx"),
        str(workdir / "overtime_optdrv.xlsx"), str(workdir / "hris_overtime.xlsx"))


def extract(workdir, track, names):
    return RUNS[track][0]({**RUNS[track][2], "sheet_names": names}, workdir)


def compare(workdir, track, names):
    return RUNS[track][1]({**RUNS[track][2], "sheet_names": names}, workdir)


def check(workdir, track, names):
    return department_check(workdir, **{track: names})


def warnings(caplog):
    return [m for m in caplog.messages if "from Sheet Names" in m]


@pytest.mark.parametrize("track", REPORTS)
@pytest.mark.parametrize("job", [extract, compare, check])
def test_some_names_not_found(workdir, caplog, job, track):
    report, sheets = REPORTS[track]
    found = RUNS[track][2]["sheet_names"]
    with caplog.at_level(logging.WARNING):
        assert job(workdir, track, f"{found}, NOV").success
    assert warnings(caplog) == [
        f'{report}: sheet "NOV" from Sheet Names isn\'t in the workbook. Its sheets: {sheets}.']


@pytest.mark.parametrize("track", REPORTS)
@pytest.mark.parametrize("job", [extract, compare, check])
def test_no_names_found_stops_the_run(workdir, job, track):
    report, sheets = REPORTS[track]
    result = job(workdir, track, "NOV, DES")
    assert not result.success
    assert result.message.startswith(f"The {report} has none of the sheets in Sheet Names.")
    assert f'Sheet Names: "NOV", "DES"\nSheets in the file: {sheets}\n' in result.message
    assert read_outputs(workdir, "2026-*.xlsx") == {}


def test_more_than_one_name_not_found(workdir, caplog):
    with caplog.at_level(logging.WARNING):
        extract(workdir, "overtime", "NOV, PTM, DES")
    assert warnings(caplog) == [
        'Overtime report: sheets "NOV", "DES" from Sheet Names aren\'t in the workbook. Its sheets: "PTM", "TMP".']


def test_no_warning_when_every_name_is_found(workdir, caplog):
    with caplog.at_level(logging.WARNING):
        for track in RUNS:
            for job in (extract, compare):
                assert job(workdir, track, RUNS[track][2]["sheet_names"]).success
        assert department_check(workdir).success
    assert warnings(caplog) == []
