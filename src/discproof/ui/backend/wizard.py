"""Drive setup wizard: the UI front end to drive calibration
(:mod:`discproof.verify.calibration`), saved to drives.toml."""

from __future__ import annotations

import contextlib
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from discproof.drive.sense import DriveError
from discproof.engine.profile import DriveProfile
from discproof.ui.backend.controller import Backend
from discproof.ui.backend.dispatch import run_in_thread
from discproof.verify.calibration import Calibration, apply, measure, propose


class DriveWizard(QObject):
    changed = Signal()

    def __init__(self, backend: Backend) -> None:
        super().__init__()
        self.backend = backend
        self._running = False
        self._step = ""
        self._steps: list[str] = []
        self._result: dict[str, Any] = {}
        self._cal: Calibration | None = None
        self._offset: int | None = None
        self._error = ""

    def _get(self) -> dict[str, Any]:
        return {
            "running": self._running,
            "step": self._step,
            "steps": list(self._steps),
            "result": dict(self._result),
            "error": self._error,
            "offset": self._offset if self._offset is not None else 0,
            "hasResult": self._cal is not None,
        }

    status = Property("QVariantMap", _get, notify=changed)

    def _set_step(self, text: str) -> None:
        self._step = text
        self._steps.append(text)
        self.changed.emit()

    @Slot()
    def start(self) -> None:
        b = self.backend
        path, disc = b.drive_path, b.disc
        if self._running or path is None or disc is None:
            self._error = "Insert an audio CD first." if disc is None else ""
            self.changed.emit()
            return
        self._running, self._steps, self._error, self._cal = True, [], "", None
        self._result = {}
        self.changed.emit()
        post = b.post
        lookup = b.ar_lookup
        base = b.record.profile if b.record else DriveProfile()

        def step(text: str) -> None:
            post(lambda: self._set_step(text))

        def work() -> None:
            try:
                drive = b.open_drive(path)
            except DriveError as exc:
                msg = str(exc)
                post(lambda: self._failed(msg))
                return
            try:
                caps = None
                with contextlib.suppress(AttributeError, DriveError):
                    caps = drive.capabilities()  # type: ignore[attr-defined]
                max_x = caps.max_read_speed_x if caps and caps.max_read_speed_x else 48.0
                step("Looking up the AccurateRip drive offset list")
                listed = b.drive_list_offset()
                cal = measure(
                    drive,
                    disc.toc,
                    base,
                    lookup=lookup,
                    listed=listed,
                    max_speed_x=max_x,
                    on_step=step,
                )
            except DriveError as exc:
                msg = str(exc)
                post(lambda: self._failed(msg))
                return
            finally:
                drive.close()
            post(lambda: self._finished(cal))

        run_in_thread("drive-wizard", work)

    def _failed(self, message: str) -> None:
        self._running = False
        self._error = message
        self.changed.emit()

    def _finished(self, cal: Calibration) -> None:
        self._cal = cal
        rec = self.backend.record
        proposed = propose(rec, cal) if rec else 0
        self._offset = proposed
        report = cal.features
        assert report is not None  # the wizard always detects features
        c = report.cache
        listed = cal.listed.offset
        self._result = {
            "caches": c.caches_audio,
            "cacheSectors": c.cache_sectors or 0,
            "fuaWorks": bool(c.fua_works),
            "seekAway": bool(c.seek_away_works),
            "accurateStream": report.accurate_stream,
            "c2Supported": report.c2.supported,
            "c2Trusted": report.c2.trusted,
            "c2Tested": report.c2.tested,
            "overread": report.overread_leadin and report.overread_leadout,
            "listOffset": listed if listed is not None else "",
            "listInfo": cal.listed.info,
            "discNote": cal.disc_note,
            "candidates": list(cal.candidates),
            "listAgrees": listed is not None and listed in cal.candidates,
            "proposed": proposed,
            "notes": list(report.notes),
        }
        self._set_step("Done")
        self._running = False
        self.changed.emit()

    @Slot(int)
    def setOffset(self, offset: int) -> None:
        self._offset = offset
        self.changed.emit()

    @Slot(result=bool)
    def save(self) -> bool:
        b = self.backend
        rec, cal = b.record, self._cal
        if rec is None or cal is None:
            return False
        chosen = self._offset if self._offset is not None else rec.profile.read_offset
        apply(rec, cal, chosen)
        try:
            b.store.save()
        except OSError as exc:
            self._error = f"Cannot save: {exc}"
            self.changed.emit()
            return False
        b.apply_drive_record(rec)
        return True
