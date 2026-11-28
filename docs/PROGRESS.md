# Progress

A log of what has been done on Cellmate, newest first. Add an entry whenever a piece of work is merged or a release goes out.

## Current state (2026-11-28)

- **Version on master:** 1.0.4 (`model/version.py`)
- **Last merged work:** PR #15, merged 2026-02-24
- **Open issues:** #7 (time out not calculated) and #6 (sort exported data). See [PLAN.md](PLAN.md).
- **Local checkout:** still on `8-move-extract-buttons-into-left-panel`, two merged PRs behind `origin/master`.

## History

### 2026-02-24: Progress dialog and bug fixes (PR #15, v1.0.4)
- Extract and Compare now run on a background `Worker` (`ui/widget/worker.py`), with a modal `LoadingDialog` (`ui/widget/loading_dialog.py`). The window no longer freezes while files are processed.
- Fixed `AttendanceComparator` so it clears its index between runs. Before this, a second comparison would include data left over from the first.
- Fixed the overtime page's "missing file" message, which used to say "Attendance".

### 2026-02-12: Extract and Compare buttons moved to the left panel (PR #14, closes #8)
- The buttons now sit under the drop areas, which frees space in the settings panel.
- The App Info tab gained "Open Templates Folder" and "View Releases" buttons, and it checks for updates automatically the first time it is shown.

### 2026-02-04: Issue #5 closed (scrollable right panel)
- No `QScrollArea` was found in the code. The fix still needs to be confirmed (see PLAN.md).

### 2025-12-21: Application icon (PR #13)
- Added `data/icon.icns` and `data/icon.ico`, set the icon at runtime in `main.py`, and updated BUILD_INSTRUCTIONS.md.

### 2025-12-20: Distribution setup (PRs #10, #11, #12)
- Templates now live in a user-writable app-data folder (`model/helper/app_data.py`).
- Added the GitHub update checker, the central `model/version.py`, PyInstaller build instructions, and minor cleanups.

### 2025-12-19: Comparison and extraction improvements (PR #9)
- Added the Overtime OPTDRV page and improved the comparison and extraction logic.

### 2025-11-20: Overtime page (PR #4)
- Added overtime extraction and comparison.

### 2025-11-10: Attendance handles OPTDRV (PR #3)

### 2025-11-02: Attendance tab (PR #2)
- Added the first extraction and comparison pipeline, templates, and `BaseProcessor`.

### 2025-09-11: Base UI (PR #1)
- First PySide6 window, tabs and widgets.
