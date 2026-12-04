"""Drive setup from the command line: the same calibration as the UI's drive wizard
(:mod:`discproof.verify.calibration`), printed.

discproof-drivecheck                    # features + AccurateRip, first drive
discproof-drivecheck /dev/sr0 --no-features
discproof-drivecheck --save             # store results in drives.toml

Needs an audio CD in the drive; for offset detection it must be in AccurateRip.
Nobody chooses an offset here: one disc's offset is recorded and adopted once a
second disc confirms it; the drive list's is adopted unless this disc contradicts it.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from discproof.config.drives import DriveStore
from discproof.config.paths import migrate_legacy_dirs
from discproof.drive.device import Drive
from discproof.drive.enumerate import list_drives
from discproof.drive.sense import DriveError
from discproof.verify.accuraterip import ArLookup, ar_disc_id
from discproof.verify.calibration import (
    Calibration,
    ListedOffset,
    apply,
    listed_offset,
    measure,
)
from discproof.verify.features import FeatureReport
from discproof.verify.online import AccurateRipClient, drive_offset_list
from discproof.verify.verify import offset_test_tracks


def _yn(v: bool | None) -> str:
    return "unknown" if v is None else ("yes" if v else "no")


def _print_features(report: FeatureReport) -> None:
    c = report.cache
    print(
        f"   caches audio:      {_yn(c.caches_audio)}" + ("" if c.consistent else " (inconsistent)")
    )
    if c.caches_audio:
        print(f"   cache window:      {c.cache_sectors} sectors (estimated, with margin)")
        print(f"   FUA flush works:   {_yn(c.fua_works)}")
        print(f"   seek-away works:   {_yn(c.seek_away_works)}")
    print(f"   accurate stream:   {_yn(report.accurate_stream)}")
    c2 = report.c2
    print(
        f"   C2 pointers:       supported {_yn(c2.supported)}, "
        f"errors seen {c2.errors_seen}, "
        f"missed {c2.missed}, false flags {c2.false_flags} -> trusted {_yn(c2.trusted)}"
    )
    print(f"   overread lead-in:  {_yn(report.overread_leadin)}")
    print(f"   overread lead-out: {_yn(report.overread_leadout)}")
    for n in report.notes:
        print(f"   note: {n}")


def _print_offsets(cal: Calibration) -> None:
    print(f"   disc: {cal.disc_id}")
    print(
        f"   drive list: {cal.listed.info}"
        + (f": {cal.listed.offset:+d}" if cal.listed.offset is not None else "")
    )
    for m in cal.matches[:3]:
        print(f"   offset {m.offset:+d}: tracks {list(m.tracks)}, confidence {m.confidence}")
    print(f"   {cal.disc_note}")


def run(path: str, *, features: bool, accuraterip: bool, save: bool) -> int:
    store = DriveStore()
    with Drive.open(path) as drive:
        inq = drive.inquiry()
        print(f"== {path}: {inq.vendor} {inq.product} (firmware {inq.revision})")
        if not drive.wait_ready(30):
            print("no disc in drive")
            return 1
        toc = drive.read_toc()
        if not toc.audio_tracks:
            print("disc has no audio tracks")
            return 1
        rec = store.get_or_create(inq.vendor, inq.product, inq.revision)
        print(f"   stored profile: offset {rec.profile.read_offset:+d} ({rec.offset_source.value})")

        lookup, listed = ArLookup(), ListedOffset(None, "not checked")
        if accuraterip:
            listed = listed_offset(drive_offset_list, inq.vendor, inq.product)
            lookup = AccurateRipClient().fetch(ar_disc_id(toc))
            if lookup.responses:
                print(f"   reading tracks {offset_test_tracks(toc)} to detect the offset...")
        caps = drive.capabilities() if features else None
        max_x = caps.max_read_speed_x if caps and caps.max_read_speed_x else 48.0
        if features:
            print(f"\n-- feature detection (max speed {max_x:.0f}x)")
        cal = measure(
            drive,
            toc,
            rec.profile,
            lookup=lookup,
            listed=listed,
            features=features,
            max_speed_x=max_x,
            on_step=lambda s: print(f"   {s}..."),
        )
        if cal.features is not None:
            _print_features(cal.features)
        if accuraterip:
            print("\n-- AccurateRip")
            if lookup.error:
                print(f"   offline: {lookup.error}")
            _print_offsets(cal)

        apply(rec, cal)
        confirmed = rec.confirmed_offset()
        print(
            f"\n   discs observed: {len(rec.offset_observations)}; confirmed offset: "
            + (f"{confirmed:+d}" if confirmed is not None else "none yet")
        )
        print(f"   resulting offset: {rec.profile.read_offset:+d} ({rec.offset_source.value})")
        print(f"   resulting profile: {rec.profile}")
        if save:
            store.save()
            print(f"   saved to {store.path}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="discproof-drivecheck", description=__doc__)
    parser.add_argument("device", nargs="?", help="device node, e.g. /dev/sr0")
    parser.add_argument("--no-features", action="store_true", help="skip feature detection")
    parser.add_argument("--no-accuraterip", action="store_true", help="skip the online part")
    parser.add_argument("--save", action="store_true", help="store results in drives.toml")
    args = parser.parse_args(argv)
    migrate_legacy_dirs()
    target = args.device or next((d.path for d in list_drives()), None)
    if target is None:
        print("no optical drive found", file=sys.stderr)
        return 1
    try:
        return run(
            target,
            features=not args.no_features,
            accuraterip=not args.no_accuraterip,
            save=args.save,
        )
    except DriveError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
