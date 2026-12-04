"""The Rip: one disc to one album folder.

Probes the pre-gaps, extracts, verifies against AccurateRip, encodes, tags and writes
the CUE sheet and log, then ejects. Runs on the caller's thread; cancel, pause and
resume arrive through a shared :class:`~discproof.engine.control.RipControl`.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from discproof.drive.device import DiscInfo
from discproof.drive.msf import frames_to_timestamp
from discproof.drive.sense import DriveError
from discproof.engine.control import CancelledError, RipControl
from discproof.engine.events import Event, TrackDone, TrackResult
from discproof.engine.extract import Extractor
from discproof.engine.gaps import GapDetector, GapResult
from discproof.engine.profile import DriveProfile, ExtractionSettings
from discproof.engine.source import AudioSource
from discproof.metadata.coverart import Cover
from discproof.metadata.model import ReleaseMeta
from discproof.output.album import AlbumOutput, AlbumWriter, OutputSettings
from discproof.output.outcome import TrackAr, track_ar
from discproof.verify.accuraterip import ArLookup, TrackVerdict

log = logging.getLogger(__name__)


class RipDrive(AudioSource, Protocol):
    """An opened drive the Rip can read, probe and eject."""

    def eject(self) -> None: ...


@dataclass(frozen=True)
class RipJob:
    """Everything one Rip needs to know, decided before it starts."""

    disc: DiscInfo
    release: ReleaseMeta
    output: OutputSettings
    profile: DriveProfile = field(default_factory=DriveProfile)
    extraction: ExtractionSettings = field(default_factory=ExtractionSettings)
    drive_name: str = ""
    cover: Cover | None = None
    ar: ArLookup = field(default_factory=ArLookup)
    detect_gaps: bool = True
    eject: bool = False


class RipAbortedError(Exception):
    """The Rip stopped before writing anything (cancelled early, or the album folder
    exists and the policy is to skip it). The message is fit to show the user."""


# ---------------------------------------------------------------- events


@dataclass(frozen=True, slots=True)
class GapsProbing:
    done: int
    total: int


@dataclass(frozen=True, slots=True)
class GapsFound:
    results: dict[int, GapResult]


@dataclass(frozen=True, slots=True)
class TrackRipped:
    """A track finished a pass. ``verdict`` is its AccurateRip verdict and ``ar`` what
    that verdict means (copy pass only: the test pass is not verified)."""

    pass_name: str
    result: TrackResult
    verdict: TrackVerdict | None
    ar: TrackAr = TrackAr.NOT_CHECKED


#: The engine's events (with TrackDone replaced by TrackRipped) plus the Rip's own.
RipEvent = Event | GapsProbing | GapsFound | TrackRipped


def _ignore(_e: RipEvent) -> None:
    pass


# ---------------------------------------------------------------- the Rip


def rip(
    drive: RipDrive,
    job: RipJob,
    *,
    control: RipControl,
    on_event: Callable[[RipEvent], None] = _ignore,
) -> AlbumOutput:
    """Rip ``job.disc`` from ``drive`` into an album folder.

    Returns the album once its folder exists, even if the Rip was cancelled part way
    (``report.cancelled``). Raises :class:`RipAbortedError` when nothing was written,
    and lets :class:`~discproof.drive.sense.DriveError` through.
    """
    try:
        pregaps, peaks, notes = _probe_gaps(drive, job, control, on_event)
        control.checkpoint()
    except CancelledError:
        raise RipAbortedError("Rip cancelled") from None

    writer = AlbumWriter(
        job.output,
        job.release,
        job.disc,
        drive=job.drive_name,
        profile=job.profile,
        extraction=job.extraction,
        cover=job.cover,
        ar=job.ar,
        pregaps=pregaps,
        gap_peaks=peaks,
        notes=notes,
    )
    if writer.prepare() is None:
        raise RipAbortedError("The album folder already exists")

    def forward(event: Event) -> None:
        if isinstance(event, TrackDone):
            # The Extractor hands the copy pass's audio to on_track before emitting
            # TrackDone, so the verdict is ready here.
            n = event.result.number
            if event.pass_name == "copy":
                verdict = writer.verdicts.get(n)
                ar = track_ar(n, verdict, job.ar)
                on_event(TrackRipped(event.pass_name, event.result, verdict, ar))
            else:
                on_event(TrackRipped(event.pass_name, event.result, None))
        else:
            on_event(event)

    extraction = Extractor(
        drive,
        job.profile,
        job.extraction,
        toc=job.disc.toc,
        on_event=forward,
        on_track=writer.on_track,
        control=control,
    ).run()
    output = writer.finish(extraction)
    if job.eject and not extraction.cancelled:
        try:
            drive.eject()
        except DriveError as exc:
            log.info("eject failed: %s", exc)
    return output


def _probe_gaps(
    drive: RipDrive,
    job: RipJob,
    control: RipControl,
    on_event: Callable[[RipEvent], None],
) -> tuple[dict[int, int], dict[int, int | None], list[str]]:
    """Pre-gaps of the ripped tracks and of the tracks after them (their INDEX 00 lies
    in the ripped file), plus track 1's hidden-track check; and the notes for the log."""
    if not job.detect_gaps:
        return {}, {}, []
    toc = job.disc.toc
    audio = [t.number for t in toc.audio_tracks]
    selected = set(job.extraction.tracks or audio)
    wanted = sorted((selected | {n + 1 for n in selected} | {audio[0]}) & set(audio))
    on_event(GapsProbing(0, len(wanted)))
    detector = GapDetector(drive, toc)
    results: dict[int, GapResult] = {}
    for i, n in enumerate(wanted):
        control.checkpoint()
        results[n] = detector.detect(n)
        on_event(GapsProbing(i + 1, len(wanted)))
    on_event(GapsFound(dict(results)))

    notes: list[str] = []
    first = toc.track(audio[0])
    htoa = results.get(first.number)
    if (
        first.number == 1
        and first.start > 0
        and htoa is not None
        and htoa.quiet is False
        and not job.extraction.rip_htoa
    ):
        notes.append(
            f"The hidden track before track 1 ({frames_to_timestamp(first.start)}) "
            'contains audio and was not ripped; choose "Rip as track 00" in Settings '
            "to keep it"
        )
    for n, r in sorted(results.items()):
        if r.pregap and not r.confirmed and n != first.number:
            notes.append(f"The pre-gap of track {n} could not be confirmed (±2 sectors)")
    pregaps = {n: r.pregap for n, r in results.items()}
    peaks = {n: r.peak for n, r in results.items()}
    return pregaps, peaks, notes
