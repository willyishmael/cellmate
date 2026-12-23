"""The log file: written in the app data folder, capped in size, and holds caught errors."""

import logging

import pytest

from conftest import END, MSC_OVERTIME, START
from model.helper import log_setup
from view_model.overtime_view_model import OvertimeViewModel


@pytest.fixture
def log_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(log_setup, "app_data_dir", lambda: tmp_path)
    root = logging.getLogger()
    before = list(root.handlers), root.level
    log_setup.setup_logging()
    yield tmp_path
    for h in root.handlers:
        if h not in before[0]:
            h.close()
    root.handlers, root.level = before


def read_log(log_dir):
    for h in logging.getLogger().handlers:
        h.flush()
    return (log_dir / "cellmate.log").read_text(encoding="utf-8")


def test_run_is_logged(log_dir, workdir):
    OvertimeViewModel().extract_overtime(MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"))
    text = read_log(log_dir)
    assert "Processing sheet: TMP for company code: TMP" in text
    assert text.count("Saved ") == 2  # PTM, TMP
    assert "PM: no data from 2026-11-26 to 2026-12-25, so no file was saved." in text


def test_failure_is_logged_with_details(log_dir, workdir):
    result = OvertimeViewModel().extract_overtime(MSC_OVERTIME, START, END, str(workdir / "missing.xlsx"))
    assert not result.success
    text = read_log(log_dir)
    assert "ERROR view_model.overtime_view_model: Extract failed" in text
    assert "Traceback" in text


def test_log_file_is_capped(log_dir, monkeypatch):
    [handler] = [h for h in logging.getLogger().handlers if isinstance(h, log_setup.RotatingFileHandler)]
    handler.maxBytes = 1000
    for i in range(200):
        logging.getLogger("test").info("line %s %s", i, "x" * 50)
    files = sorted(p.name for p in log_dir.iterdir())
    assert files == ["cellmate.log", "cellmate.log.1", "cellmate.log.2"]
    assert all((log_dir / f).stat().st_size <= 1100 for f in files)
