"""Where output files are saved: the setting, the folder chosen before a run, and the processors."""

import pytest

from conftest import END, MSC_ATTENDANCE, MSC_OVERTIME, START
from model.department_check.department_checker import DepartmentChecker
from model.helper import app_settings
from model.helper.app_settings import ASK, FOLDER, NEXT_TO_REPORT
from model.overtime.overtime_comparator import OvertimeComparator
from model.overtime.overtime_extractor import OvertimeExtractor
from ui.widget import output_folder


@pytest.fixture
def appdata(tmp_path, monkeypatch):
    folder = tmp_path / "appdata"
    monkeypatch.setattr(app_settings, "app_data_dir", lambda: folder)
    return folder


# --- the setting ------------------------------------------------------------------------------


def test_default_is_next_to_the_report(appdata):
    assert app_settings.get_save_location() == (NEXT_TO_REPORT, "")


def test_setting_is_saved_and_read_back(appdata):
    app_settings.set_save_location(FOLDER, "/data/out")
    assert app_settings.get_save_location() == (FOLDER, "/data/out")
    assert (appdata / "settings.json").exists()


@pytest.mark.parametrize("content", ["{bad", '{"save_mode": "somewhere"}', "[1, 2]"])
def test_unreadable_or_unknown_setting_falls_back_to_the_default(appdata, content):
    appdata.mkdir()
    (appdata / "settings.json").write_text(content)
    assert app_settings.get_save_location()[0] == NEXT_TO_REPORT


def test_unknown_mode_is_refused(appdata):
    with pytest.raises(ValueError):
        app_settings.set_save_location("cloud")


# --- the folder chosen before a run -------------------------------------------------------------


@pytest.fixture
def dialogs(monkeypatch):
    """Record warnings and folder dialogs instead of showing them; set "answer" to pick a folder."""
    seen = {"warnings": [], "starts": [], "answer": ""}
    monkeypatch.setattr(output_folder.QMessageBox, "warning",
                        staticmethod(lambda parent, title, text: seen["warnings"].append(text)))

    def ask(parent, title, start):
        seen["starts"].append(start)
        return seen["answer"]
    monkeypatch.setattr(output_folder.QFileDialog, "getExistingDirectory", staticmethod(ask))
    return seen


def test_choose_next_to_the_report(appdata, dialogs, tmp_path):
    assert output_folder.choose_output_dir(None, str(tmp_path / "report.xlsx")) == (True, None)


def test_choose_fixed_folder(appdata, dialogs, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    app_settings.set_save_location(FOLDER, str(out))
    assert output_folder.choose_output_dir(None, str(tmp_path / "report.xlsx")) == (True, str(out))


def test_missing_fixed_folder_stops_the_run(appdata, dialogs, tmp_path):
    app_settings.set_save_location(FOLDER, str(tmp_path / "unplugged"))
    assert output_folder.choose_output_dir(None, str(tmp_path / "report.xlsx")) == (False, None)
    assert "doesn't exist" in dialogs["warnings"][0]
    assert "Settings tab" in dialogs["warnings"][0]


def test_ask_each_time(appdata, dialogs, tmp_path):
    report = tmp_path / "reports" / "report.xlsx"
    report.parent.mkdir()
    asked = tmp_path / "asked"
    asked.mkdir()
    app_settings.set_save_location(ASK)

    # Cancel stops the run; the dialog starts in the report's folder
    assert output_folder.choose_output_dir(None, str(report)) == (False, None)
    assert dialogs["starts"] == [str(report.parent)]

    # A chosen folder is used and remembered for next time
    dialogs["answer"] = str(asked)
    assert output_folder.choose_output_dir(None, str(report)) == (True, str(asked))
    output_folder.choose_output_dir(None, str(report))
    assert dialogs["starts"][-1] == str(asked)


# --- the processors save in the chosen folder ---------------------------------------------------


def saved(folder):
    return sorted(f.name for f in folder.glob("2026-*.xlsx"))


def test_extract_saves_in_the_chosen_folder(workdir, tmp_path):
    out = tmp_path / "out"
    OvertimeExtractor().extract(MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"), str(out))
    assert len(saved(out)) == 2  # PTM and TMP; the sample has no PM data
    assert saved(workdir) == []


def test_compare_saves_in_the_chosen_folder(workdir, tmp_path):
    out = tmp_path / "out"
    OvertimeComparator().compare(
        MSC_OVERTIME, START, END, str(workdir / "overtime_msc.xlsx"), str(workdir / "hris_overtime.xlsx"),
        None, str(out),
    )
    assert len(saved(out)) == 2  # PTM and TMP; the sample has no PM data
    assert saved(workdir) == []


def test_department_check_saves_in_the_chosen_folder(workdir, tmp_path):
    out = tmp_path / "out"
    path = DepartmentChecker().check(
        MSC_ATTENDANCE, MSC_OVERTIME, None, START, END,
        str(workdir / "attendance_msc.xlsx"), str(workdir / "overtime_msc.xlsx"), None,
        str(workdir / "hris_overtime.xlsx"), None, str(out),
    )
    assert path.parent == out
    assert saved(out) == [path.name]
    assert saved(workdir) == []
