"""Drive calibration: measuring a drive with one disc, proposing its read offset, and
storing the result in its :class:`~discproof.config.drives.DriveRecord`.

The setup wizard and ``discproof-drivecheck`` are two front ends to this module, so
they measure the same way and record the same way. The offset sources keep the
meaning ``drives.toml`` gives them: DISC only once two discs agree.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from discproof.config.drives import DriveRecord, OffsetSource, confirmed_offset
from discproof.drive.toc import Toc
from discproof.engine.profile import DriveProfile
from discproof.engine.source import AudioSource
from discproof.verify.accuraterip import ArLookup, ar_disc_id
from discproof.verify.features import FeatureDetector, FeatureReport
from discproof.verify.offsets import (
    DriveOffsetEntry,
    OffsetMatch,
    find_drive_offset,
    offset_candidates,
)
from discproof.verify.online import OnlineError
from discproof.verify.verify import detect_offset_from_disc


@dataclass(frozen=True, slots=True)
class ListedOffset:
    """The drive's entry in the AccurateRip drive offset list."""

    offset: int | None  # None: not listed, or the list could not be fetched
    info: str  # "Vendor - Model (N submissions)", or why there is no offset


def listed_offset(
    entries: Callable[[], Sequence[DriveOffsetEntry]], vendor: str, product: str
) -> ListedOffset:
    try:
        entry = find_drive_offset(list(entries()), vendor, product)
    except OnlineError as exc:
        return ListedOffset(None, str(exc))
    if entry is None or entry.offset is None:
        return ListedOffset(None, "not in the AccurateRip drive list")
    return ListedOffset(
        entry.offset, f"{entry.vendor} - {entry.model} ({entry.submissions} submissions)"
    )


@dataclass(frozen=True, slots=True)
class Calibration:
    """What one disc told us about a drive."""

    features: FeatureReport | None  # None: feature detection was skipped
    listed: ListedOffset
    disc_id: str  # the AccurateRip disc ID (dBAR-...), the observation's key
    in_database: bool | None  # the disc in AccurateRip; None: not checked
    candidates: tuple[int, ...]  # offsets this disc supports (several: ambiguous)
    matches: tuple[OffsetMatch, ...] = ()  # every offset that matched, best first

    @property
    def disc_note(self) -> str:
        if len(self.candidates) == 1:
            return f"This disc supports {self.candidates[0]:+d}"
        if self.candidates:
            return f"This disc has pressings at {len(self.candidates)} offsets (ambiguous)"
        if self.in_database is False:
            return "This disc is not in AccurateRip"
        if self.in_database is None:
            return "AccurateRip could not be checked"
        return "No offset matched on this disc"


def _ignore(_step: str) -> None:
    pass


def measure(
    drive: AudioSource,
    toc: Toc,
    base: DriveProfile,
    *,
    lookup: ArLookup,
    listed: ListedOffset,
    features: bool = True,
    max_speed_x: float = 48.0,
    on_step: Callable[[str], None] = _ignore,
) -> Calibration:
    """Run feature detection (unless ``features`` is off) and, if AccurateRip knows
    the disc, read a few tracks to find the offsets it supports. ``base`` is the
    drive's current profile: the offset search reads with its cache handling."""
    report = None
    if features:
        report = FeatureDetector(drive, toc, max_speed_x=max_speed_x, on_step=on_step).run()
    candidates: list[int] = []
    matches: list[OffsetMatch] = []
    if lookup.responses:
        on_step("Detecting the read offset from this disc")
        profile = report.apply(base) if report else base
        matches = detect_offset_from_disc(drive, toc, list(lookup.responses), profile)
        candidates = offset_candidates(matches)
    return Calibration(
        report,
        listed,
        ar_disc_id(toc).filename,
        lookup.in_database,
        tuple(candidates),
        tuple(matches),
    )


def propose(record: DriveRecord, cal: Calibration) -> int:
    """The offset to suggest: one confirmed by two discs, else the drive list's
    (unless this disc contradicts it), else this disc's only candidate, else the
    current one."""
    observed = dict(record.offset_observations)
    if cal.candidates:
        observed[cal.disc_id] = sorted(cal.candidates)
    confirmed = confirmed_offset(observed)
    if confirmed is not None:
        return confirmed
    listed = cal.listed.offset
    if listed is not None and (not cal.candidates or listed in cal.candidates):
        return listed
    if len(cal.candidates) == 1:
        return cal.candidates[0]
    return record.profile.read_offset


def apply(
    record: DriveRecord, cal: Calibration, chosen: int | None = None, *, today: str | None = None
) -> None:
    """Store a calibration in ``record``: the measured features, this disc's
    observation and an offset. ``chosen`` is the offset the user picked; None means
    nobody chose (drivecheck), so only a confirmed or drive-list offset is adopted
    and a manual offset is left alone."""
    if cal.features is not None:
        _apply_features(record, cal.features)
        record.features_tested = today or dt.date.today().isoformat()
    record.observe_offsets(cal.disc_id, list(cal.candidates))  # adopts a confirmed offset
    confirmed = record.confirmed_offset()
    if chosen is None:
        proposal = propose(record, cal)
        if record.offset_source is OffsetSource.MANUAL or proposal == confirmed:
            return
        if proposal == cal.listed.offset and record.offset_source in (
            OffsetSource.DEFAULT,
            OffsetSource.DRIVE_LIST,
        ):
            record.set_offset(proposal, OffsetSource.DRIVE_LIST)
        return
    if chosen == confirmed:
        source = OffsetSource.DISC
    elif chosen == cal.listed.offset:
        source = OffsetSource.DRIVE_LIST
    else:
        source = OffsetSource.MANUAL
    record.set_offset(chosen, source)


def _is_c2_note(note: str) -> bool:
    return note.startswith("C2 ")


def _apply_features(record: DriveRecord, report: FeatureReport) -> None:
    """The measured features replace the stored ones, except an earlier C2 verdict
    when this disc could not judge C2 (it read without errors): then the verdict and
    its notes stay."""
    before = record.profile
    record.profile = report.apply(before)
    keep_c2 = report.c2.supported and not report.c2.tested and before.c2_supported
    if keep_c2:
        record.profile = replace(record.profile, c2_trusted=before.c2_trusted)
        record.notes = [n for n in record.notes if _is_c2_note(n)] + [
            n for n in report.notes if not _is_c2_note(n)
        ]
    else:
        record.notes = list(report.notes)
