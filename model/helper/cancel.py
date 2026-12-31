"""Cancelling a run: the page's Worker holds a CancelToken, and the code it runs checks it.

    check_cancelled()   between files and rows: raises RunCancelled once Cancel was clicked
    begin_saving()      before the first file is saved: from here on the run can't be cancelled

Both use the token of the thread they are called on, and do nothing without one (as in the tests).
"""

from __future__ import annotations

import threading
from typing import Callable


class RunCancelled(BaseException):
    """The run was cancelled. Only the Worker catches it.

    Not an Exception, so an "except Exception" on the way doesn't take it for an error.
    """


class CancelToken:
    def __init__(self, on_saving: Callable[[], None] | None = None):
        self._lock = threading.Lock()  # cancel() or saving comes first, never both
        self._cancelled = False
        self._saving = False
        self._on_saving = on_saving

    def cancel(self) -> bool:
        """Ask the run to stop. False when it is already saving, so it goes on."""
        with self._lock:
            if not self._saving:
                self._cancelled = True
            return self._cancelled

    def check(self) -> None:
        if self._cancelled:
            raise RunCancelled

    def begin_saving(self) -> None:
        with self._lock:
            self.check()
            self._saving = True
        if self._on_saving:
            self._on_saving()


_current = threading.local()


def use_token(token: CancelToken | None) -> None:
    """The token of the run on this thread; None when the run ends."""
    _current.token = token


def check_cancelled() -> None:
    token = getattr(_current, "token", None)
    if token:
        token.check()


def begin_saving() -> None:
    token = getattr(_current, "token", None)
    if token:
        token.begin_saving()
