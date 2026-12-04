"""Drive access: one user of the drive at a time; background readers give way."""

from __future__ import annotations

import threading
import time

import pytest

from discproof.drive.sense import DriveError
from discproof.drive_access import DriveAccess, DriveBusyError


class FakeDrive:
    def __init__(self, log: list[str], name: str) -> None:
        self.log, self.name = log, name

    def close(self) -> None:
        self.log.append(f"close {self.name}")


def access(log: list[str]) -> DriveAccess:
    count = iter(range(100))
    return DriveAccess(lambda path: FakeDrive(log, f"{path}#{next(count)}"))  # type: ignore[arg-type,return-value]


def test_a_use_opens_and_closes_the_drive() -> None:
    log: list[str] = []
    with access(log).use("/dev/sr0") as u:
        assert u.drive.name == "/dev/sr0#0"  # type: ignore[attr-defined]
        assert not u.interrupted.is_set()
    assert log == ["close /dev/sr0#0"]


def test_the_drive_is_closed_and_freed_after_an_error() -> None:
    log: list[str] = []
    a = access(log)
    with pytest.raises(RuntimeError), a.use("/dev/sr0"):
        raise RuntimeError("boom")
    assert log == ["close /dev/sr0#0"]
    with a.use("/dev/sr0"):  # free again
        pass


def test_a_failed_open_frees_the_drive() -> None:
    a = DriveAccess(lambda path: (_ for _ in ()).throw(DriveError("no medium")))  # type: ignore[arg-type,return-value]
    with pytest.raises(DriveError), a.use("/dev/sr0"):
        pass
    with pytest.raises(DriveError), a.use("/dev/sr0"):  # not DriveBusyError
        pass


def test_a_second_foreground_user_is_refused_at_once() -> None:
    a = access([])
    with a.use("/dev/sr0"):
        started = time.monotonic()
        with pytest.raises(DriveBusyError), a.use("/dev/sr0"):
            pass
        assert time.monotonic() - started < 1.0


def test_a_background_user_is_refused_while_the_drive_is_in_use() -> None:
    a = access([])
    with a.use("/dev/sr0"), pytest.raises(DriveBusyError), a.use("/dev/sr0", background=True):
        pass


def test_a_foreground_user_interrupts_the_background_reader_and_waits_for_it() -> None:
    log: list[str] = []
    a = access(log)
    inside = threading.Event()

    def reader() -> None:
        with a.use("/dev/sr0", background=True) as u:
            inside.set()
            while not u.interrupted.wait(0.01):
                pass  # reading CD-Text and ISRCs, checking between commands
            time.sleep(0.05)  # finish the current command
            log.append("reader stopped")

    t = threading.Thread(target=reader, daemon=True)
    t.start()
    assert inside.wait(2)
    with a.use("/dev/sr0"):
        log.append("rip")
    t.join(2)
    assert log == ["reader stopped", "close /dev/sr0#0", "rip", "close /dev/sr0#1"]


def test_a_background_reader_that_does_not_give_way_makes_the_drive_busy() -> None:
    a = access([])
    a.YIELD_TIMEOUT_S = 0.2
    release = threading.Event()
    inside = threading.Event()

    def stubborn() -> None:
        with a.use("/dev/sr0", background=True):
            inside.set()
            release.wait(5)

    t = threading.Thread(target=stubborn, daemon=True)
    t.start()
    assert inside.wait(2)
    with pytest.raises(DriveBusyError), a.use("/dev/sr0"):
        pass
    release.set()
    t.join(2)


def test_busy_says_who_has_the_drive() -> None:
    a = access([])
    with (
        a.use("/dev/sr0", purpose="ripping"),
        pytest.raises(DriveBusyError) as exc,
        a.use("/dev/sr0", purpose="drive setup"),
    ):
        pass
    assert "ripping" in str(exc.value)


def test_a_new_background_reader_replaces_the_old_one() -> None:
    """Reading the disc again (F5, or a new disc) while the last read is still busy."""
    log: list[str] = []
    a = access(log)
    inside = threading.Event()

    def old_reader() -> None:
        with a.use("/dev/sr0", background=True) as u:
            inside.set()
            while not u.interrupted.wait(0.01):
                pass
            log.append("old reader stopped")

    t = threading.Thread(target=old_reader, daemon=True)
    t.start()
    assert inside.wait(2)
    with a.use("/dev/sr0", background=True):
        log.append("new reader")
    t.join(2)
    assert log == ["old reader stopped", "close /dev/sr0#0", "new reader", "close /dev/sr0#1"]
