"""Cancel, pause and resume for a rip: one object shared by every stage, so a request
made at any moment reaches whichever stage is running."""

from __future__ import annotations

import threading


class CancelledError(Exception):
    """Raised by :meth:`RipControl.checkpoint` once the rip has been cancelled."""


class RipControl:
    """Thread-safe: the UI calls cancel/pause/resume while the rip thread checkpoints."""

    def __init__(self) -> None:
        self._cancel = threading.Event()
        self._running = threading.Event()
        self._running.set()

    def cancel(self) -> None:
        self._cancel.set()
        self._running.set()  # a paused rip must wake up to notice

    def pause(self) -> None:
        if not self._cancel.is_set():
            self._running.clear()

    def resume(self) -> None:
        self._running.set()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    @property
    def paused(self) -> bool:
        return not self._running.is_set()

    def checkpoint(self) -> None:
        """Block while paused; raise :class:`CancelledError` once cancelled."""
        self._running.wait()
        if self._cancel.is_set():
            raise CancelledError
