"""The rip outcome: how a Rip and each of its tracks turned out.

The one place that decides it. The log, the tags, the track list, the results card
and the notification all ask here, so they can't disagree.
"""

from __future__ import annotations

import enum
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from discproof.verify.accuraterip import ArLookup, TrackVerdict

if TYPE_CHECKING:
    from discproof.output.report import AlbumReport


class TrackAr(enum.Enum):
    """What AccurateRip says about one ripped track."""

    ACCURATE = "accurate"  # a database checksum matched
    NOT_ACCURATE = "not accurate"  # the database has the track; nothing matched
    NOT_IN_DATABASE = "not in database"  # the database has no entry for the disc/track
    NOT_CHECKED = "not checked"  # AccurateRip was not asked, or the track not verified
    NOT_APPLICABLE = "not applicable"  # the hidden track: AccurateRip has no entry


def track_ar(number: int, verdict: TrackVerdict | None, lookup: ArLookup) -> TrackAr:
    if number == 0:
        return TrackAr.NOT_APPLICABLE
    if lookup.in_database is False:
        return TrackAr.NOT_IN_DATABASE
    if lookup.in_database is None or verdict is None:
        return TrackAr.NOT_CHECKED
    if verdict.accurate:
        return TrackAr.ACCURATE
    if verdict.max_confidence:
        return TrackAr.NOT_ACCURATE
    return TrackAr.NOT_IN_DATABASE


class RipVerdict(enum.Enum):
    """How the whole Rip turned out, the first that applies in this order."""

    CANCELLED = "cancelled"
    ERRORS = "errors"  # a track failed to read or encode, or a later step failed
    ACCURATE = "accurate"  # every numbered track verified
    NOT_ALL_ACCURATE = "not all accurate"
    NOT_IN_DATABASE = "not in database"
    NOT_CHECKED = "not checked"


@dataclass(frozen=True, slots=True)
class RipOutcome:
    verdict: RipVerdict
    accurate: int  # numbered tracks AccurateRip verified
    total: int  # numbered tracks ripped (the hidden track is not counted)
    suspicious: int  # tracks with suspicious positions, the hidden track included
    confidence: int  # the best confidence of an accurate track; 0 if none

    @property
    def headline(self) -> str:
        match self.verdict:
            case RipVerdict.CANCELLED:
                return "Rip cancelled"
            case RipVerdict.ERRORS:
                return "Finished with errors"
            case RipVerdict.ACCURATE:
                return f"All {self.total} tracks accurately ripped"
            case RipVerdict.NOT_ALL_ACCURATE:
                return f"{self.accurate} of {self.total} tracks accurately ripped"
            case RipVerdict.NOT_IN_DATABASE:
                return "Ripped — disc not in AccurateRip"
            case RipVerdict.NOT_CHECKED:
                return "Ripped — AccurateRip not checked"


def rip_outcome(report: AlbumReport, errors: Sequence[str] = ()) -> RipOutcome:
    """Classify a finished Rip. ``errors`` are failures outside the report (such as
    ReplayGain); per-track failures are already in it."""
    numbered = [t for t in report.tracks if t.number > 0]
    accurate = [t for t in numbered if report.track_ar(t) is TrackAr.ACCURATE]
    lookup = report.ar_lookup
    if report.cancelled:
        verdict = RipVerdict.CANCELLED
    elif errors or not report.ok:
        verdict = RipVerdict.ERRORS
    elif not numbered or lookup.in_database is None:
        verdict = RipVerdict.NOT_CHECKED
    elif lookup.in_database is False:
        verdict = RipVerdict.NOT_IN_DATABASE
    elif len(accurate) == len(numbered):
        verdict = RipVerdict.ACCURATE
    else:
        verdict = RipVerdict.NOT_ALL_ACCURATE
    return RipOutcome(
        verdict,
        accurate=len(accurate),
        total=len(numbered),
        suspicious=sum(1 for t in report.tracks if t.rip and t.rip.suspicious),
        confidence=max((t.ar.confidence for t in accurate if t.ar), default=0),
    )
