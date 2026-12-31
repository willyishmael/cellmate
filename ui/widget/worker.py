import logging
import threading

from PySide6.QtCore import QThread, Signal

from model.helper.cancel import CancelToken, RunCancelled, use_token
from model.helper.log_parts import parts as log_parts

logger = logging.getLogger(__name__)


class Worker(QThread):
    """A reusable worker thread for running long-running operations without blocking the UI."""
    
    finished = Signal(object)  # Emits the result
    error = Signal(str)         # Emits error message
    cancelled = Signal()        # The run stopped after cancel(), with nothing saved
    saving = Signal()           # The run is saving its files: too late to cancel
    # The thread id (too big for a Qt int), so a log panel can pick out this run's lines.
    # Ids are reused by later threads, so the panel stops watching when the run ends.
    started_in_thread = Signal(object)
    ended_in_thread = Signal(object)

    def __init__(self, func, *args):
        super().__init__()
        self.func = func
        self.args = args
        self._token = CancelToken(on_saving=self.saving.emit)

    def cancel(self) -> bool:
        """Ask the run to stop. False when it is already saving, so it goes on."""
        return self._token.cancel()

    def run(self):
        self.started_in_thread.emit(threading.get_ident())
        use_token(self._token)
        try:
            result = self.func(*self.args)
            self.finished.emit(result)
        except RunCancelled:
            logger.info("Cancelled. No file was saved.", extra=log_parts("cancelled"))
            self.cancelled.emit()
        except Exception as e:
            logger.exception("Background job failed", extra=log_parts("stop"))
            self.error.emit(str(e))
        finally:
            use_token(None)
            self.ended_in_thread.emit(threading.get_ident())
