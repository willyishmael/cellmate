"""Update now: picking the installer from a release, the download checks, and the Settings tab button.

Everything runs on fake release data; nothing is downloaded or installed.
"""

import hashlib
import io
import json
import time
import urllib.error
from pathlib import Path

import pytest

from model.helper import updater

INSTALLER = b"fake installer " * 1000
SHA = hashlib.sha256(INSTALLER).hexdigest()
URL = "https://github.com/willyishmael/cellmate/releases/download/2.11.0/Cellmate-Setup-2.11.0.exe"


def release(assets=None, tag="2.11.0"):
    if assets is None:
        assets = [
            {"name": "Cellmate-2.11.0.dmg", "size": 10, "browser_download_url": URL.replace("Setup-2.11.0.exe", "2.11.0.dmg")},
            {"name": "Cellmate-Setup-2.11.0.exe", "size": len(INSTALLER), "digest": f"sha256:{SHA}",
             "browser_download_url": URL},
        ]
    return {"tag_name": tag, "assets": assets}


class FakeResponse(io.BytesIO):
    def __init__(self, data: bytes):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}


@pytest.fixture
def serve(monkeypatch):
    """serve(data) makes every request in updater return data; serve(error=...) makes it fail."""
    def serve(data: bytes = b"", error: Exception = None):
        def urlopen(request, timeout=None):
            if error:
                raise error
            return FakeResponse(data)
        monkeypatch.setattr(updater.urllib.request, "urlopen", urlopen)
    return serve


# --- picking the installer -----------------------------------------------------------------------


def test_picks_the_installer_for_the_release_version():
    setup = updater.find_setup_file(release(tag="v2.11.0"))
    assert (setup.version, setup.name, setup.url, setup.size, setup.sha256) == (
        "2.11.0", "Cellmate-Setup-2.11.0.exe", URL, len(INSTALLER), SHA)


def test_no_checksum_when_github_gives_none():
    [_, exe] = release()["assets"]
    del exe["digest"]
    assert updater.find_setup_file(release([exe])).sha256 is None


@pytest.mark.parametrize("data, message", [
    (release(assets=[]), "The 2.11.0 release has no Windows installer (Cellmate-Setup-2.11.0.exe)."),
    (release(tag=""), "The latest release has no version."),
    (release(assets=[{"name": "Cellmate-Setup-2.11.0.exe", "size": 1, "browser_download_url": "https://example.com/x.exe"}]),
     "The download link for Cellmate-Setup-2.11.0.exe isn't on GitHub."),
])
def test_release_without_a_usable_installer(data, message):
    with pytest.raises(updater.UpdateError, match=message.replace("(", r"\(").replace(")", r"\)")):
        updater.find_setup_file(data)


def test_fetch_reads_the_latest_release(serve):
    serve(json.dumps(release()).encode())
    assert updater.fetch_setup_file().name == "Cellmate-Setup-2.11.0.exe"


def test_fetch_without_internet(serve):
    serve(error=urllib.error.URLError("no route to host"))
    with pytest.raises(updater.UpdateError, match="Couldn't reach GitHub"):
        updater.fetch_setup_file()


# --- the download ----------------------------------------------------------------------------------


def setup_file(**changes):
    setup = updater.find_setup_file(release())
    for key, value in changes.items():
        setattr(setup, key, value)
    return setup


def test_download_checks_and_saves_the_installer(serve, tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "CHUNK", 4096)
    serve(INSTALLER)
    seen = []
    path = updater.download(setup_file(), tmp_path, progress=lambda done, total: seen.append((done, total)))
    assert path == tmp_path / "Cellmate-Setup-2.11.0.exe"
    assert path.read_bytes() == INSTALLER
    assert len(seen) > 1 and seen[-1] == (len(INSTALLER), len(INSTALLER))
    assert [p.name for p in tmp_path.iterdir()] == [path.name]  # no .part file left


@pytest.mark.parametrize("data, setup, message", [
    (INSTALLER[:-10], {}, "The download is incomplete"),
    (INSTALLER, {"sha256": "0" * 64}, "doesn't match the release"),
])
def test_bad_download_is_refused_and_removed(serve, tmp_path, data, setup, message):
    serve(data)
    with pytest.raises(updater.UpdateError, match=message):
        updater.download(setup_file(**setup), tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_download_without_internet(serve, tmp_path):
    serve(error=urllib.error.URLError("timed out"))
    with pytest.raises(updater.UpdateError, match="The download failed"):
        updater.download(setup_file(), tmp_path)


def test_cancel_stops_the_download(serve, tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "CHUNK", 4096)
    serve(INSTALLER)
    seen = []
    with pytest.raises(updater.UpdateCancelled):
        updater.download(setup_file(), tmp_path, progress=lambda d, t: seen.append(d), cancelled=lambda: bool(seen))
    assert len(seen) == 1
    assert list(tmp_path.iterdir()) == []


def test_installer_runs_with_progress_only():
    assert updater.installer_command(Path("C:/Temp/Cellmate-Setup-2.11.0.exe"))[1:] == [
        "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]


# --- the Settings tab ---------------------------------------------------------------------------------


@pytest.fixture
def page(qapp, tmp_path, monkeypatch):
    """The Settings tab on Windows with an update to 2.11.0. Message boxes are recorded, not shown;
    the question is answered from page.answer."""
    from model.helper import app_settings
    from ui.page import settings_page as module
    monkeypatch.setattr(app_settings, "app_data_dir", lambda: tmp_path / "appdata")
    monkeypatch.setattr(module, "CAN_UPDATE", True)
    busy = []
    p = module.SettingsPage(is_busy=lambda: bool(busy))
    p.busy, p.messages, p.answer, p.events = busy, [], module.QMessageBox.Yes, []
    for kind in ("information", "warning"):
        monkeypatch.setattr(module.QMessageBox, kind,
                            staticmethod(lambda *args, kind=kind: p.messages.append((kind, args[2]))))
    monkeypatch.setattr(module.QMessageBox, "question",
                        staticmethod(lambda *args: p.messages.append(("question", args[2])) or p.answer))
    monkeypatch.setattr(module.QApplication, "quit", staticmethod(lambda: p.events.append("quit")))
    monkeypatch.setattr(updater, "start_installer", lambda path: p.events.append(("install", Path(path).name)))
    monkeypatch.setattr(updater, "fetch_setup_file", lambda: setup_file())
    # Never download for real, even if a test doesn't expect a download
    monkeypatch.setattr(updater, "download",
                        lambda setup, progress, cancelled: p.events.append("download") or tmp_path / setup.name)
    p._on_update_result("update", "2.11.0", "https://github.com/willyishmael/cellmate/releases/tag/2.11.0")
    return p


def wait_for_download(qapp, page):
    deadline = time.monotonic() + 10
    while page._download and not page._download.isFinished() and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    for _ in range(5):  # deliver the worker's last signals
        qapp.processEvents()


@pytest.mark.parametrize("status, can_update, shown", [
    ("update", True, True),
    ("update", False, False),  # macOS: the GitHub link only
    ("current", True, False),
    ("ahead", True, False),
])
def test_button_only_when_an_update_can_be_installed(page, monkeypatch, status, can_update, shown):
    from ui.page import settings_page as module
    monkeypatch.setattr(module, "CAN_UPDATE", can_update)
    page._on_update_result(status, "2.11.0", "https://github.com/x")
    assert page.btn_update.isHidden() is not shown


def test_failed_check_hides_the_button(page):
    page._on_update_error("timed out")
    assert page.btn_update.isHidden()


def test_update_downloads_installs_and_closes(page, qapp):
    page.btn_update.click()
    wait_for_download(qapp, page)
    assert page.messages == [("question", "Update to 2.11.0? Cellmate will close and reopen.")]
    assert page.events == ["download", ("install", "Cellmate-Setup-2.11.0.exe"), "quit"]


def test_no_update_while_a_run_is_going(page):
    page.busy.append(True)
    page.btn_update.click()
    assert page.messages == [("information", "Wait for Extract, Compare or the Department Check to finish, then try again.")]
    assert page._download is None and page.events == []


def test_answering_no_does_nothing(page):
    from ui.page.settings_page import QMessageBox
    page.answer = QMessageBox.No
    page.btn_update.click()
    assert page._download is None and page.events == []


def test_failed_download_says_why_and_keeps_the_link(page, qapp, monkeypatch):
    def fail(setup, progress, cancelled):
        raise updater.UpdateError("The download is incomplete (10 of 20 bytes).")
    monkeypatch.setattr(updater, "download", fail)
    page.btn_update.click()
    wait_for_download(qapp, page)
    assert page.messages[-1] == ("warning", "The download is incomplete (10 of 20 bytes).\n\n"
                                            "You can still get the update from GitHub.")
    assert page.events == []
    assert page.btn_update.isEnabled()
    assert not page.update_link.isHidden()


def test_cancel_closes_quietly(page, qapp, monkeypatch):
    def cancelled(setup, progress, cancelled):
        raise updater.UpdateCancelled()
    monkeypatch.setattr(updater, "download", cancelled)
    page.btn_update.click()
    wait_for_download(qapp, page)
    assert [kind for kind, _ in page.messages] == ["question"]
    assert page.events == []
    assert page.btn_update.isEnabled()


def test_main_window_knows_when_a_run_is_going(qapp, templates_file, tmp_path, monkeypatch):
    from model.helper import app_settings
    from ui.main_window import MainWindow
    monkeypatch.setattr(app_settings, "app_data_dir", lambda: tmp_path / "appdata")
    window = MainWindow()
    assert window._is_running() is False

    class Running:
        def isRunning(self):
            return True
    window.overtime_page.worker = Running()
    assert window._is_running() is True
