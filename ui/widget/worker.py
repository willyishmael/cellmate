import logging
import threading

from PySide6.QtCore import QThread, Signal

from model.helper.log_parts import parts as log_parts

logger = logging.getLogger(__name__)


class Worker(QThread):
    """A reusable worker thread for running long-running operations without blocking the UI."""
    
    finished = Signal(object)  # Emits the result
    error = Signal(str)         # Emits error message
    # The thread id (too big for a Qt int), so a log panel can pick out this run's lines.
    # Ids are reused by later threads, so the panel stops watching when the run ends.
    started_in_thread = Signal(object)
    ended_in_thread = Signal(object)

    def __init__(self, func, *args):
        super().__init__()
        self.func = func
        self.args = args

    def run(self):
        self.started_in_thread.emit(threading.get_ident())
        try:
            result = self.func(*self.args)
            self.finished.emit(result)
        except Exception as e:
            logger.exception("Background job failed", extra=log_parts("stop"))
            self.error.emit(str(e))
        finally:
            self.ended_in_thread.emit(threading.get_ident())
