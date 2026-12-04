"""The rip outcome: one classifier for what the log, the tags, the track list, the
results card and the notification say about a Rip."""

from __future__ import annotations

from dataclasses import replace

import pytest
from reports import clean_report, offline_report, troubled_report

from discproof.output.outcome import RipVerdict, TrackAr, rip_outcome, track_ar
from discproof.verify.accuraterip import ArChecksums, ArLookup, TrackVerdict

SUMS = ArChecksums(0x11111111, 0x22222222)
ACCURATE = TrackVerdict(1, SUMS, v1_confidence=None, v2_confidence=12, max_confidence=12)
MISMATCH = TrackVerdict(1, SUMS, max_confidence=12)
UNKNOWN = TrackVerdict(1, SUMS)  # the disc is in the database, this track is not
FOUND = ArLookup.found([])
ABSENT = ArLookup.absent()
FAILED = ArLookup.failed("AccurateRip unreachable")
NOT_CHECKED = ArLookup()


# ---------------------------------------------------------------- the lookup


def test_lookup_states() -> None:
    assert FOUND.in_database is True and FOUND.responses == ()
    assert ABSENT.in_database is False and ABSENT.responses is None
    assert FAILED.in_database is None and FAILED.error == "AccurateRip unreachable"
    assert NOT_CHECKED.in_database is None and NOT_CHECKED.error is None


# ---------------------------------------------------------------- one track


@pytest.mark.parametrize(
    ("number", "verdict", "lookup", "expected"),
    [
        (1, ACCURATE, FOUND, TrackAr.ACCURATE),
        (1, MISMATCH, FOUND, TrackAr.NOT_ACCURATE),
        (1, UNKNOWN, FOUND, TrackAr.NOT_IN_DATABASE),
        (1, UNKNOWN, ABSENT, TrackAr.NOT_IN_DATABASE),
        (1, None, ABSENT, TrackAr.NOT_IN_DATABASE),
        (1, None, FAILED, TrackAr.NOT_CHECKED),
        (1, None, NOT_CHECKED, TrackAr.NOT_CHECKED),
        (1, None, FOUND, TrackAr.NOT_CHECKED),  # not verified (e.g. cancelled first)
        (0, None, FOUND, TrackAr.NOT_APPLICABLE),  # the hidden track
    ],
)
def test_track_ar(
    number: int, verdict: TrackVerdict | None, lookup: ArLookup, expected: TrackAr
) -> None:
    assert track_ar(number, verdict, lookup) is expected


# ---------------------------------------------------------------- the whole rip


def test_clean_rip_is_accurate() -> None:
    o = rip_outcome(clean_report())
    assert o.verdict is RipVerdict.ACCURATE
    assert (o.accurate, o.total, o.suspicious) == (3, 3, 0)
    assert o.headline == "All 3 tracks accurately ripped"


def test_errors_win_over_accuracy() -> None:
    o = rip_outcome(troubled_report())
    assert o.verdict is RipVerdict.ERRORS
    assert o.headline == "Finished with errors"


def test_errors_outside_the_report_count() -> None:
    """A ReplayGain failure is only in the album's error list."""
    o = rip_outcome(clean_report(), errors=["metaflac: ReplayGain failed"])
    assert o.verdict is RipVerdict.ERRORS


def test_cancelled_wins_over_everything() -> None:
    o = rip_outcome(offline_report())
    assert o.verdict is RipVerdict.CANCELLED and o.headline == "Rip cancelled"


def test_some_tracks_not_accurate() -> None:
    base = clean_report()
    tracks = (base.tracks[0], replace(base.tracks[1], ar=MISMATCH), base.tracks[2])
    o = rip_outcome(replace(base, tracks=tracks))
    assert o.verdict is RipVerdict.NOT_ALL_ACCURATE
    assert o.headline == "2 of 3 tracks accurately ripped"


def test_disc_not_in_database() -> None:
    base = clean_report()
    tracks = tuple(replace(t, ar=None) for t in base.tracks)
    o = rip_outcome(replace(base, tracks=tracks, ar_lookup=ABSENT))
    assert o.verdict is RipVerdict.NOT_IN_DATABASE
    assert o.headline == "Ripped — disc not in AccurateRip"


def test_not_checked() -> None:
    base = clean_report()
    tracks = tuple(replace(t, ar=None) for t in base.tracks)
    o = rip_outcome(replace(base, tracks=tracks, ar_lookup=FAILED))
    assert o.verdict is RipVerdict.NOT_CHECKED
    assert o.headline == "Ripped — AccurateRip not checked"


def test_only_the_hidden_track_is_not_all_zero_accurate() -> None:
    """With no numbered track ripped there is nothing to verify: not "All 0 tracks"."""
    base = troubled_report()
    hidden = tuple(t for t in base.tracks if t.number == 0)
    o = rip_outcome(replace(base, tracks=(replace(hidden[0], error=None),)))
    assert o.total == 0
    assert o.verdict is RipVerdict.NOT_CHECKED


def test_confidence_is_the_best_accurate_track() -> None:
    o = rip_outcome(clean_report())
    best = max(t.ar.confidence for t in clean_report().tracks if t.ar and t.ar.accurate)
    assert o.confidence == best
