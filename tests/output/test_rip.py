"""The Rip: a whole disc to an album folder, on VirtualDrive, through rip() alone."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from discs import drive, noise_disc
from test_album import LENGTHS, release, responses

from discproof.drive.constants import SAMPLES_PER_SECTOR
from discproof.drive.device import DiscInfo
from discproof.engine.control import RipControl
from discproof.engine.profile import DriveProfile, ExtractionSettings
from discproof.output.album import ExistingPolicy, OutputSettings
from discproof.rip import GapsFound, RipAbortedError, RipEvent, RipJob, TrackRipped, rip
from discproof.verify.accuraterip import ArLookup

NO_CACHE = DriveProfile(caches_audio=False)


def job(tmp_path: Path, toc, audio: bytes | None = None, **kw) -> RipJob:  # type: ignore[no-untyped-def]
    fields = {
        "disc": DiscInfo(toc),
        "release": release(toc),
        "output": OutputSettings(tmp_path / "Music", workers=2),
        "profile": NO_CACHE,
        "extraction": ExtractionSettings(),
        "drive_name": "VIRTUAL DRIVE",
        "ar": ArLookup.found(responses(audio, toc)) if audio is not None else ArLookup(),
    }
    fields.update(kw)
    return RipJob(**fields)  # type: ignore[arg-type]


def test_cancel_after_gap_probing_writes_nothing(tmp_path: Path) -> None:
    """The cancel lands between gap probing and extraction: nothing may be written."""
    audio, toc = noise_disc(LENGTHS)
    control = RipControl()

    def on_event(e: RipEvent) -> None:
        if isinstance(e, GapsFound):
            control.cancel()

    with pytest.raises(RipAbortedError, match="cancelled"):
        rip(drive(audio, toc), job(tmp_path, toc), control=control, on_event=on_event)
    assert not (tmp_path / "Music").exists()


def test_cancel_before_start_writes_nothing(tmp_path: Path) -> None:
    audio, toc = noise_disc(LENGTHS)
    control = RipControl()
    control.cancel()
    with pytest.raises(RipAbortedError):
        rip(drive(audio, toc), job(tmp_path, toc, detect_gaps=False), control=control)
    assert not (tmp_path / "Music").exists()


def test_cancel_during_extraction_keeps_a_log_and_does_not_eject(tmp_path: Path) -> None:
    audio, toc = noise_disc(LENGTHS)
    d = drive(audio, toc)
    control = RipControl()

    def on_event(e: RipEvent) -> None:
        if isinstance(e, TrackRipped):
            control.cancel()

    out = rip(d, job(tmp_path, toc, eject=True), control=control, on_event=on_event)
    assert out.report.cancelled
    assert out.cue is None and sorted(out.tracks) == [1]
    assert "Extraction was cancelled" in out.log.read_text()
    assert not d.ejected


def test_finished_rip_is_verified_and_ejects(tmp_path: Path) -> None:
    audio, toc = noise_disc(LENGTHS)
    d = drive(audio, toc)
    events: list[RipEvent] = []
    out = rip(
        d, job(tmp_path, toc, audio, eject=True), control=RipControl(), on_event=events.append
    )
    assert out.ok
    assert d.ejected
    ripped = [e for e in events if isinstance(e, TrackRipped)]
    assert [e.result.number for e in ripped] == [1, 2, 3]
    assert all(e.verdict is not None and e.verdict.accurate for e in ripped)


def test_existing_folder_with_skip_policy_aborts(tmp_path: Path) -> None:
    audio, toc = noise_disc(LENGTHS)
    first = rip(drive(audio, toc), job(tmp_path, toc, detect_gaps=False), control=RipControl())
    settings = OutputSettings(tmp_path / "Music", existing=ExistingPolicy.SKIP)
    with pytest.raises(RipAbortedError, match="already exists"):
        rip(
            drive(audio, toc),
            job(tmp_path, toc, output=settings, detect_gaps=False),
            control=RipControl(),
        )
    assert sorted(first.tracks) == [1, 2, 3]


def htoa_disc(level: int) -> tuple[bytes, object]:
    """Three tracks after a 40-sector hidden track whose audio peaks at ``level``."""
    audio, toc = noise_disc(LENGTHS, first_start=40)
    pcm = np.frombuffer(audio, dtype="<i2").copy()
    hidden = 40 * SAMPLES_PER_SECTOR * 2
    pcm[:hidden] = 0
    pcm[:hidden:7] = level
    return pcm.tobytes(), toc


@pytest.mark.parametrize(("level", "warned"), [(0, False), (20, False), (9000, True)])
def test_hidden_track_note_only_for_real_audio(tmp_path: Path, level: int, warned: bool) -> None:
    audio, toc = htoa_disc(level)
    found: list[GapsFound] = []

    def on_event(e: RipEvent) -> None:
        if isinstance(e, GapsFound):
            found.append(e)

    settings = ExtractionSettings(tracks=(1,))
    out = rip(
        drive(audio, toc),
        job(tmp_path, toc, extraction=settings),
        control=RipControl(),
        on_event=on_event,
    )
    assert found[0].results[1].peak == level
    assert any("hidden track" in n for n in out.report.notes) is warned
    assert ("hidden track" in out.log.read_text()) is warned
