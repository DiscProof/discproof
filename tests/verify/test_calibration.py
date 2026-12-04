"""Drive calibration: what one disc tells us about a drive, what offset to propose,
and how the drive record takes it. The wizard and drivecheck both go through it."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from discs import drive, noise_disc
from test_offsets import LENGTHS, responses_for

from discproof.config.drives import DriveRecord, DriveStore, OffsetSource
from discproof.engine.profile import DriveProfile
from discproof.verify.accuraterip import ArLookup
from discproof.verify.calibration import Calibration, ListedOffset, apply, measure, propose
from discproof.verify.features import C2Result, CacheResult, FeatureReport

FEATURES = FeatureReport(
    CacheResult(caches_audio=True, consistent=True, cache_sectors=256, seek_away_works=True),
    accurate_stream=True,
    accurate_stream_consistent=True,
    c2=C2Result(supported=True),
    overread_leadin=False,
    overread_leadout=False,
    notes=("FUA ignored",),
)
LISTED = ListedOffset(6, "LG Electronics - DVDRAM GP75N (2000 submissions)")
NOT_LISTED = ListedOffset(None, "not in the AccurateRip drive list")


def record(tmp_path: Path) -> DriveRecord:
    return DriveStore(tmp_path / "drives.toml").get_or_create("HL-DT-ST", "DVDRAM GP75N", "1.01")


def cal(
    candidates: tuple[int, ...] = (),
    *,
    listed: ListedOffset = LISTED,
    disc: str = "dBAR-a",
    in_database: bool | None = True,
    features: FeatureReport | None = FEATURES,
) -> Calibration:
    return Calibration(features, listed, disc, in_database, candidates)


# ---------------------------------------------------------------- measuring


@pytest.mark.parametrize("offset", [6, -1164])
def test_measure_finds_the_offset_on_a_disc_in_accuraterip(offset: int) -> None:
    audio, toc = noise_disc(LENGTHS)
    c = measure(
        drive(audio, toc, offset=offset),
        toc,
        DriveProfile(caches_audio=False),
        lookup=ArLookup.found(responses_for(audio, toc)),
        listed=NOT_LISTED,
        features=False,
    )
    assert c.candidates == (offset,) and c.in_database is True and c.features is None
    assert c.disc_id.startswith("dBAR-005-")


def test_measure_without_accuraterip_finds_no_offset() -> None:
    audio, toc = noise_disc(LENGTHS)
    steps: list[str] = []
    c = measure(
        drive(audio, toc),
        toc,
        DriveProfile(caches_audio=False),
        lookup=ArLookup.absent(),
        listed=NOT_LISTED,
        features=False,
        on_step=steps.append,
    )
    assert c.candidates == () and c.in_database is False
    assert c.disc_note == "This disc is not in AccurateRip"


@pytest.mark.parametrize(
    ("c", "note"),
    [
        (cal((6,)), "This disc supports +6"),
        (cal((6, 652)), "This disc has pressings at 2 offsets (ambiguous)"),
        (cal(()), "No offset matched on this disc"),
        (cal((), in_database=None), "AccurateRip could not be checked"),
    ],
)
def test_disc_note(c: Calibration, note: str) -> None:
    assert c.disc_note == note


# ---------------------------------------------------------------- proposing


def test_propose_prefers_an_offset_confirmed_by_two_discs(tmp_path: Path) -> None:
    rec = record(tmp_path)
    rec.offset_observations = {"dBAR-x": [30], "dBAR-y": [30]}
    assert propose(rec, cal((6,))) == 30


def test_propose_takes_the_drive_list_unless_this_disc_contradicts_it(tmp_path: Path) -> None:
    rec = record(tmp_path)
    assert propose(rec, cal(())) == 6  # disc says nothing
    assert propose(rec, cal((6, 652))) == 6  # disc agrees (among others)
    assert propose(rec, cal((30,))) == 30  # disc contradicts: its single candidate


def test_propose_keeps_the_current_offset_when_nothing_is_known(tmp_path: Path) -> None:
    rec = record(tmp_path)
    rec.set_offset(12, OffsetSource.MANUAL)
    assert propose(rec, cal((6, 652), listed=NOT_LISTED)) == 12


# ---------------------------------------------------------------- applying


def test_apply_stores_features_and_the_observation(tmp_path: Path) -> None:
    rec = record(tmp_path)
    apply(rec, cal((6,)), 6, today="2026-12-04")
    assert rec.profile.caches_audio and rec.profile.cache_sectors == 256
    assert rec.offset_observations == {"dBAR-a": [6]}
    assert rec.features_tested == "2026-12-04" and rec.notes == ["FUA ignored"]


def test_one_disc_is_not_a_disc_confirmed_offset(tmp_path: Path) -> None:
    """DISC means two discs agreed (drives.toml's rule). Accepting one disc's offset in
    the wizard is the user's choice: MANUAL until a second disc confirms it."""
    rec = record(tmp_path)
    apply(rec, cal((30,), listed=NOT_LISTED), 30)
    assert rec.profile.read_offset == 30 and rec.offset_source is OffsetSource.MANUAL


def test_second_disc_confirms(tmp_path: Path) -> None:
    rec = record(tmp_path)
    apply(rec, cal((30,), listed=NOT_LISTED, disc="dBAR-a"), 30)
    apply(rec, cal((30,), listed=NOT_LISTED, disc="dBAR-b"), 30)
    assert rec.offset_source is OffsetSource.DISC


def test_choosing_the_list_offset(tmp_path: Path) -> None:
    rec = record(tmp_path)
    apply(rec, cal(()), 6)
    assert rec.profile.read_offset == 6 and rec.offset_source is OffsetSource.DRIVE_LIST


def test_any_other_choice_is_manual(tmp_path: Path) -> None:
    rec = record(tmp_path)
    apply(rec, cal((6,)), 12)
    assert rec.profile.read_offset == 12 and rec.offset_source is OffsetSource.MANUAL


def test_keeping_a_confirmed_offset_keeps_its_source(tmp_path: Path) -> None:
    rec = record(tmp_path)
    rec.observe_offsets("dBAR-x", [6])
    rec.observe_offsets("dBAR-y", [6])
    apply(rec, cal(()), 6)
    assert rec.offset_source is OffsetSource.DISC


def test_automatic_apply_adopts_only_list_or_confirmed_offsets(tmp_path: Path) -> None:
    """drivecheck has nobody to choose: one disc's candidate is recorded, not adopted."""
    rec = record(tmp_path)
    apply(rec, cal((30,), listed=NOT_LISTED))
    assert rec.profile.read_offset == 0 and rec.offset_source is OffsetSource.DEFAULT
    assert rec.offset_observations == {"dBAR-a": [30]}
    apply(rec, cal(()))
    assert rec.profile.read_offset == 6 and rec.offset_source is OffsetSource.DRIVE_LIST


def test_automatic_apply_never_overrides_a_manual_offset(tmp_path: Path) -> None:
    rec = record(tmp_path)
    rec.set_offset(12, OffsetSource.MANUAL)
    apply(rec, cal(()))
    assert rec.profile.read_offset == 12 and rec.offset_source is OffsetSource.MANUAL


def test_without_features_the_profile_keeps_its_measurements(tmp_path: Path) -> None:
    rec = record(tmp_path)
    apply(rec, cal((6,), features=None), 6, today="2026-12-04")
    assert rec.profile.caches_audio is DriveProfile().caches_audio
    assert rec.features_tested is None


def test_a_clean_disc_keeps_an_earlier_c2_verdict(tmp_path: Path) -> None:
    """C2 can only be judged when errors occur. A clean disc must not undo a scratched
    disc's verdict, nor drop the note that records it."""
    rec = record(tmp_path)
    rec.profile = FEATURES.apply(rec.profile)
    rec.profile = replace(rec.profile, c2_trusted=True)
    rec.notes = ["C2 tested 2026-11-22 with a scratched disc: 47 errors seen, 0 missed."]
    untested = replace(FEATURES, notes=("C2 is supported but the disc read without errors.",))
    apply(rec, cal((6,), features=untested), 6)
    assert rec.profile.c2_trusted is True
    assert rec.notes == ["C2 tested 2026-11-22 with a scratched disc: 47 errors seen, 0 missed."]


def test_a_tested_c2_verdict_replaces_the_old_one(tmp_path: Path) -> None:
    rec = record(tmp_path)
    rec.profile = replace(rec.profile, c2_supported=True, c2_trusted=True)
    rec.notes = ["C2 tested earlier: fine."]
    bad = C2Result(supported=True, errors_seen=40, missed=9)
    apply(rec, cal((6,), features=replace(FEATURES, c2=bad, notes=("C2 missed errors.",))), 6)
    assert rec.profile.c2_trusted is False and rec.notes == ["C2 missed errors."]
