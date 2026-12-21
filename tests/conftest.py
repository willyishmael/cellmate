"""Shared setup for the tests.

Each test runs Extract or Compare on copies of the sample workbooks in
tests/fixtures/ and checks the output files against a saved copy in
tests/expected/. After an intended output change, refresh the saved copies:

    pytest --update-expected

and review the diff of tests/expected/ before committing.
"""

import json
import os
import shutil
from datetime import date, datetime, time
from pathlib import Path

import pytest
from openpyxl import load_workbook

import model.helper.date_utils as date_utils

FIXTURES = Path(__file__).parent / "fixtures"
EXPECTED = Path(__file__).parent / "expected"

# The period the sample workbooks cover.
START = "2026-11-26"
END = "2026-12-25"

ALL_CODES = {"PM": True, "PTM": True, "TMP": True}

# Template settings that match the sample workbooks (see each build script).
MSC_ATTENDANCE = {
    "company_codes": ALL_CODES,
    "employee_id_column": "2",
    "employee_name_column": "3",
    "company_code_column": "5",
    "data_start_row": "5",
    "date_header_row": "4",
    "row_counter_column": "1",
    "sheet_names": "MSC",
    "ignore_list": "OBI-90010124",
    "time_off_only": False,
    "template_name": "MSC",
}

PROD_ATTENDANCE = {
    "company_codes": {"PM": False, "PTM": True, "TMP": True},
    "employee_id_column": "2",
    "employee_name_column": "3",
    "company_code_column": "5",
    "data_start_row": "6",
    "date_header_row": "5",
    "row_counter_column": "1",
    "sheet_names": "ABSEN PENGAWAS & CHEKER",
    "ignore_list": "",
    "time_off_only": False,
    "template_name": "PROD",
}

OPTDRV_ATTENDANCE = {
    "company_codes": ALL_CODES,
    "employee_id_column": "4",
    "employee_name_column": "2",
    "company_code_column": "5",
    "data_start_row": "6",
    "date_header_row": "5",
    "row_counter_column": "1",
    "sheet_names": "OPERATOR RENTAL DAN PRO, DRIVER RENTAL DAN PRO",
    "ignore_list": "",
    "time_off_only": True,
    "template_name": "OPTDRV",
}

MSC_OVERTIME = {
    "company_codes": ALL_CODES,
    "employee_id_column": "3",
    "data_start_row": "9",
    "row_counter_column": "11",
    "sheet_names": "TMP, PTM",
    "template_name": "MSC",
}

OPTDRV_OVERTIME = {
    "company_codes": ALL_CODES,
    "employee_id_column": "3",
    "employee_name_column": "2",
    "company_code_column": "5",
    "data_start_row": "4",
    "date_header_row": "3",
    "row_counter_column": "1",
    "sheet_names": "REKAP DRV, REKAP OPR",
    "template_name": "OPTDRV",
}


def pytest_addoption(parser):
    parser.addoption(
        "--update-expected",
        action="store_true",
        help="Rewrite tests/expected/ from the current output instead of checking it.",
    )


class _DatetimeMeta(type):
    def __instancecheck__(cls, obj):
        return isinstance(obj, datetime)


@pytest.fixture
def set_today(monkeypatch):
    """Call set_today(datetime(...)) to make format_date() see that day as today."""

    def set_today(today: datetime):
        class FakeDatetime(datetime, metaclass=_DatetimeMeta):
            @classmethod
            def now(cls, tz=None):
                return today

        monkeypatch.setattr(date_utils, "datetime", FakeDatetime)

    return set_today


def edit_workbook(path: Path, edit) -> None:
    """Load a sample copy (cached values), apply edit(workbook), and save it."""
    wb = load_workbook(path, data_only=True)
    edit(wb)
    wb.save(path)


@pytest.fixture
def workdir(tmp_path):
    """A temporary folder holding copies of the sample workbooks.

    The app saves its output next to the input file, so working on copies
    keeps tests/fixtures/ clean.
    """
    for f in FIXTURES.glob("*.xlsx"):
        shutil.copy(f, tmp_path / f.name)
    return tmp_path


def _cell(value):
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    return value


def read_outputs(folder: Path, pattern: str) -> dict[str, list[list]]:
    """Every output file matching `pattern`, as {file name: rows of cell values}."""
    outputs = {}
    for f in sorted(folder.glob(pattern)):
        ws = load_workbook(f).active
        outputs[f.name] = [[_cell(v) for v in row] for row in ws.iter_rows(values_only=True)]
    return outputs


def rows_as_dicts(rows: list[list]) -> list[dict]:
    """Turn [header, row, row, ...] into a list of {header: value}."""
    header, *data = rows
    return [dict(zip(header, row)) for row in data]


def _to_json(outputs: dict[str, list[list]]) -> str:
    """JSON with one row per line, so a changed row shows as one line in a diff."""
    files = []
    for file_name, rows in outputs.items():
        lines = ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in rows)
        files.append(f"{json.dumps(file_name, ensure_ascii=False)}: [\n{lines}\n ]")
    return "{\n" + ",\n".join(files) + "\n}\n"


@pytest.fixture
def check_expected(request):
    """Compare outputs with tests/expected/<name>.json, or rewrite it with --update-expected."""
    update = request.config.getoption("--update-expected")

    def check(name: str, outputs: dict[str, list[list]]):
        assert outputs, "the run wrote no output files"
        path = EXPECTED / f"{name}.json"
        if update:
            EXPECTED.mkdir(exist_ok=True)
            path.write_text(_to_json(outputs))
            return
        assert path.exists(), f"{path.name} is missing: run pytest --update-expected"
        expected = json.loads(path.read_text())
        assert sorted(outputs) == sorted(expected), "different output files"
        for file_name, rows in expected.items():
            assert outputs[file_name] == rows, f"{file_name} differs from {path.name}"

    return check


@pytest.fixture(scope="session")
def qapp():
    """One Qt application for the widget tests, drawn offscreen (no window, own clipboard)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def templates_file(tmp_path, monkeypatch):
    """The app reads and writes tmp_path/templates.json instead of the user's file.

    Returns write(templates) to fill it; it returns the path.
    """
    import model.template_model as template_model
    path = tmp_path / "templates.json"
    path.write_text("[]")
    monkeypatch.setattr(template_model, "ensure_templates_json", lambda: path)

    def write(templates: list[dict]) -> Path:
        path.write_text(json.dumps(templates, indent=2))
        return path

    return write
