"""Update now on Windows: download the latest release's installer, check it, and start it.

The installer (installer/cellmate.iss) runs with a progress window only, replaces the app,
and reopens Cellmate. Templates and settings are outside the app folder, so they're kept.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from model.helper.update_checker import DEFAULT_REPO, USER_AGENT, _normalize_version

CHUNK = 256 * 1024
DOWNLOAD_HOST = "https://github.com/"


class UpdateError(Exception):
    """Why the update can't go ahead, in words for the user."""


class UpdateCancelled(Exception):
    pass


@dataclass
class SetupFile:
    version: str
    name: str
    url: str
    size: int
    sha256: Optional[str]  # from GitHub's asset digest, when it gives one


def setup_file_name(version: str) -> str:
    return f"Cellmate-Setup-{version}.exe"


def find_setup_file(release: dict) -> SetupFile:
    """The Windows installer in a release from the GitHub API, or UpdateError."""
    version = _normalize_version(release.get("tag_name") or "")
    if not version:
        raise UpdateError("The latest release has no version.")
    name = setup_file_name(version)
    for asset in release.get("assets") or []:
        if asset.get("name") != name:
            continue
        url = asset.get("browser_download_url") or ""
        if not url.startswith(DOWNLOAD_HOST):
            raise UpdateError(f"The download link for {name} isn't on GitHub.")
        digest = asset.get("digest") or ""
        sha256 = digest[len("sha256:"):].lower() if digest.startswith("sha256:") else None
        return SetupFile(version, name, url, int(asset.get("size") or 0), sha256)
    raise UpdateError(f"The {version} release has no Windows installer ({name}).")


def fetch_setup_file(repo: Optional[str] = None) -> SetupFile:
    """The installer of the latest published release."""
    repo = repo or os.environ.get("GITHUB_REPO") or DEFAULT_REPO
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            release = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError) as e:
        raise UpdateError(f"Couldn't reach GitHub: {e}") from e
    except json.JSONDecodeError as e:
        raise UpdateError("GitHub sent a reply Cellmate couldn't read.") from e
    return find_setup_file(release)


def download(
    setup: SetupFile,
    folder: Optional[Path] = None,
    progress: Callable[[int, int], None] = lambda done, total: None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Path:
    """Download the installer to folder (a temp folder by default) and check it.

    Calls progress(bytes done, total) as it goes. Raises UpdateCancelled when cancelled()
    turns true, and UpdateError when the download fails or isn't the expected file.
    """
    folder = folder or Path(tempfile.gettempdir()) / "Cellmate update"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / setup.name
    part = folder / (setup.name + ".part")
    sha = hashlib.sha256()
    done = 0
    request = urllib.request.Request(setup.url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=30) as response, open(part, "wb") as out:
            total = setup.size or int(response.headers.get("Content-Length") or 0)
            while True:
                if cancelled():
                    raise UpdateCancelled()
                chunk = response.read(CHUNK)
                if not chunk:
                    break
                out.write(chunk)
                sha.update(chunk)
                done += len(chunk)
                progress(done, total)
    except UpdateCancelled:
        part.unlink(missing_ok=True)
        raise
    except (urllib.error.URLError, OSError) as e:
        part.unlink(missing_ok=True)
        raise UpdateError(f"The download failed: {e}") from e

    if setup.size and done != setup.size:
        part.unlink(missing_ok=True)
        raise UpdateError(f"The download is incomplete ({done:,} of {setup.size:,} bytes).")
    if setup.sha256 and sha.hexdigest() != setup.sha256:
        part.unlink(missing_ok=True)
        raise UpdateError("The downloaded file doesn't match the release. Try again.")
    part.replace(target)
    return target


def installer_command(path: Path) -> list[str]:
    """Run the installer with a progress window only: no questions, no restart."""
    return [str(path), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]


def start_installer(path: Path) -> None:
    """Start the installer on its own, so it keeps running after Cellmate closes (Windows only)."""
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(installer_command(path), creationflags=flags, close_fds=True)
