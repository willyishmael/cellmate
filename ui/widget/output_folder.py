from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from model.helper import app_settings
from model.helper.app_settings import ASK, FOLDER


def choose_output_dir(parent: QWidget, report_file: str) -> tuple[bool, str | None]:
    """Where this run saves its output, from the setting on the Settings tab.

    Returns (go ahead, folder). The folder is None for "next to the manual report".
    Asking each time opens a folder dialog; Cancel, or a fixed folder that no longer
    exists, returns (False, None) so the run doesn't start.
    """
    mode, folder = app_settings.get_save_location()

    if mode == FOLDER:
        if folder and Path(folder).is_dir():
            return True, folder
        reason = f'The save folder "{folder}" doesn\'t exist.' if folder else "No save folder is chosen."
        QMessageBox.warning(parent, "Warning", f"{reason}\n\nChoose another one on the Settings tab.")
        return False, None

    if mode == ASK:
        last = app_settings.get_last_asked_folder()
        start = last if last and Path(last).is_dir() else str(Path(report_file).parent)
        chosen = QFileDialog.getExistingDirectory(parent, "Save the output files in", start)
        if not chosen:
            return False, None
        app_settings.set_last_asked_folder(chosen)
        return True, chosen

    return True, None  # next to the manual report
