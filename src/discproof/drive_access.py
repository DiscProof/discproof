"""Drive access: the one way the app opens a drive, one user at a time.

Two users at once would interleave their commands: ISRC reads in the middle of the
drive wizard's cache tests, or a rip reading alongside them. So every user asks
:class:`DriveAccess`:

- a **foreground** user (rip, drive setup, eject) gets the drive, or a
  :class:`DriveBusyError` at once if another foreground user has it;
- a **background** user (reading CD-Text and ISRCs after the TOC) holds it only
  until another user asks (a foreground one, or a newer read of the disc): its
  ``interrupted`` flag is set, it stops between commands, and the new user waits
  for that (up to ``YIELD_TIMEOUT_S``). A background user is refused while a
  foreground one has the drive.

Tests swap the factory for a fake drive; nothing else needs to change.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Protocol

from discproof.drive.device import DiscInfo, Drive
from discproof.drive.sense import DriveError
from discproof.engine.source import AudioSource


class DriveSession(AudioSource, Protocol):
    """What the app needs from an opened drive (a real Drive, or a fake in tests)."""

    def inquiry(self) -> Any: ...
    def wait_ready(self, timeout_s: float = 30.0, poll_s: float = 0.5) -> bool: ...
    def read_disc_info(self, *, isrc: bool = True, cdtext: bool = True) -> DiscInfo: ...
    def read_mcn(self) -> str | None: ...
    def read_cdtext(self) -> Any: ...
    def read_isrc(self, track: int) -> str | None: ...
    def eject(self) -> None: ...
    def close(self) -> None: ...


DriveFactory = Callable[[str], DriveSession]


def open_drive(path: str) -> DriveSession:
    return Drive.open(path)


class DriveBusyError(DriveError):
    """Another part of the app is using the drive. The message is fit to show."""


@dataclass(slots=True)
class DriveUse:
    drive: DriveSession
    #: Set when another user wants the drive; a background user then stops between
    #: commands. Never set for a foreground user.
    interrupted: threading.Event = field(default_factory=threading.Event)


@dataclass(slots=True)
class _Holder:
    purpose: str
    background: bool
    interrupted: threading.Event


class DriveAccess:
    #: How long a new user waits for a background reader to stop: longer than
    #: one ISRC read on a disc without ISRCs (about 6 s on the GP75N).
    YIELD_TIMEOUT_S = 15.0

    def __init__(self, factory: DriveFactory = open_drive) -> None:
        self._factory = factory
        self._lock = threading.Lock()  # held by the current user
        self._state = threading.Lock()  # guards _holder
        self._holder: _Holder | None = None

    @contextmanager
    def use(
        self, path: str, *, background: bool = False, purpose: str = "using the drive"
    ) -> Iterator[DriveUse]:
        """Open the drive at ``path`` for one user and close it afterwards. Raises
        :class:`DriveBusyError` if it is taken, and whatever opening raises."""
        self._acquire(background, purpose)
        try:
            interrupted = threading.Event()
            with self._state:
                self._holder = _Holder(purpose, background, interrupted)
            drive = self._factory(path)
            try:
                yield DriveUse(drive, interrupted)
            finally:
                drive.close()
        finally:
            with self._state:
                self._holder = None
            self._lock.release()

    def _acquire(self, background: bool, purpose: str) -> None:
        if self._lock.acquire(blocking=False):
            return
        with self._state:
            holder = self._holder
            if holder is not None and holder.background:
                holder.interrupted.set()  # foreground, or a newer read: it gives way
                wait = self.YIELD_TIMEOUT_S
            else:
                wait = 0.0
        if wait and self._lock.acquire(timeout=wait):
            return
        doing = holder.purpose if holder else "using the drive"
        raise DriveBusyError(f"The drive is busy ({doing}); try again when it has finished")
