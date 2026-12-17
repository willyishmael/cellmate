"""Send log lines to the terminal and to a log file in the app data folder."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from model.helper.app_data import app_data_dir

LOG_FILENAME = "cellmate.log"
MAX_BYTES = 2 * 1024 * 1024  # 2 MB per file
BACKUP_COUNT = 2              # cellmate.log.1 and .2 keep older lines; the oldest are dropped
FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def log_file_path() -> Path:
    return app_data_dir() / LOG_FILENAME


def setup_logging() -> None:
    """Log INFO and above to the terminal and to cellmate.log."""
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    formatter = logging.Formatter(FORMAT)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    root.addHandler(console)

    try:
        path = log_file_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8")
    except OSError:
        # The app still works without a log file
        logging.getLogger(__name__).exception("Could not open the log file; logging to the terminal only")
        return
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)
