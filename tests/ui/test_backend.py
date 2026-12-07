"""The QML-facing Backend, driven through the offline demo disc (no window)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from conftest import wait_until

pytestmark = pytest.mark.ui


@pytest.fixture
def backend(qapp: object, tmp_path: Path) -> Any:
    from discproof.ui.backend.controller import Backend
    from discproof.ui.backend.demo import demo_backend_kwargs

    kw = demo_backend_kwargs(speed=0)
    b = Backend(**kw)
    b.refreshDrives()
    wait_until(lambda: b.property("state") == "ready" and b.property("coverUrl") != "")
    return b


def prop(b: Any, name: str) -> Any:
    return b.property(name)


def test_disc_loads_and_is_identified(backend: Any) -> None:
    album = prop(backend, "album")
    assert album["present"] and album["title"] == "Estuary Sessions" and album["exact"]
    assert prop(backend, "message") == "Exact match"
    assert prop(backend, "discPresent")
    model = backend.tracks
    assert model.rowCount() == 8
    assert [r.title for r in model.rows][:2] == ["Lanterns", "Northbound"]
    assert all(r.status == "pending" and r.selected for r in model.rows)
    assert prop(backend, "coverInfo") == "900 \u00d7 900"
    profile = prop(backend, "driveProfile")
    assert profile["known"] and not profile["configured"]


def test_full_rip_reports_results(backend: Any) -> None:
    backend.startRip("")
    assert prop(backend, "state") == "ripping"
    wait_until(lambda: prop(backend, "state") == "done", timeout=120)
    res = prop(backend, "results")
    assert res["visible"] and res["total"] == 8
    assert res["accurate"] == 7 and res["suspicious"] == 1  # demo: bad sector on track 5
    assert res["headline"] == "Finished with errors" and res["tone"] == "negative"
    rows = {r.number: r for r in backend.tracks.rows}
    assert rows[5].status == "suspicious"
    assert all(
        rows[n].status == "accurate" and rows[n].confidence == 24 for n in (1, 2, 3, 4, 6, 7, 8)
    )
    assert all(len(r.crc) == 8 for r in rows.values())
    folder = Path(res["folder"])
    assert len(list(folder.glob("*.flac"))) == 8 and (folder / "cover.jpg").exists()
    log = backend.logText()
    assert "Suspicious position" in log
    # Gaps (demo: 2 s before tracks 2 and 4, 1 s before 6; Q lags a sector).
    assert (rows[2].pregap, rows[3].pregap, rows[6].pregap) == ("0:02.00", "—", "0:01.00")
    assert "Pre-gap length  0:02.00 (silent)" in log
    cue = next(folder.glob("*.cue")).read_text()
    assert cue.count("INDEX 00") == 3
    # Sector map: track 3 has recovered sectors, track 5 a suspicious one.
    _, _, rec3, sus3 = backend.sector_maps.counts(3)
    _, _, _, sus5 = backend.sector_maps.counts(5)
    assert rec3 > 0 and sus3 == 0 and sus5 >= 1
    img = backend.sector_maps.render(5, 400, 3)
    assert img.width() == 400


def test_rip_only_selected_tracks(backend: Any) -> None:
    backend.selectAll(False)
    backend.setTrackSelected(2, True)
    backend.startRip("burst")
    wait_until(lambda: prop(backend, "state") == "done", timeout=60)
    res = prop(backend, "results")
    assert res["total"] == 1 and res["accurate"] == 1
    assert [r.status for r in backend.tracks.rows if r.number != 2] == ["pending"] * 7


def test_nothing_selected(backend: Any) -> None:
    backend.selectAll(False)
    backend.startRip("")
    assert prop(backend, "state") == "ready"
    assert prop(backend, "message") == "Select at least one track"


def test_editing_album_and_tracks(backend: Any) -> None:
    backend.setAlbumField("title", "  Estuary (Remaster) ")
    backend.setAlbumField("artist", "Lantern Society")
    backend.setAlbumField("discTotal", "2")
    backend.setAlbumField("discNumber", "x")  # ignored
    backend.setTrackField(1, "title", "Lanterns (Intro)")
    album = prop(backend, "album")
    assert (album["title"], album["artist"], album["discTotal"], album["discNumber"]) == (
        "Estuary (Remaster)",
        "Lantern Society",
        2,
        1,
    )
    rows = backend.tracks.rows
    assert rows[0].title == "Lanterns (Intro)" and rows[1].artist == "Lantern Society"
    tpl = "{albumartist}/{album}/{disc_prefix}{tracknumber:02} - {title}"
    # Multi-disc (disc 1 of 2): a "Disc 1" subfolder by default, "1-01" names if off.
    assert backend.templatePreview(tpl) == (
        "Lantern Society/Estuary (Remaster)/Disc 1/01 - Lanterns (Intro).flac"
    )
    backend.setSetting("disc_subfolders", False)
    assert backend.templatePreview(tpl) == (
        "Lantern Society/Estuary (Remaster)/1-01 - Lanterns (Intro).flac"
    )
    assert backend.templatePreview("{nope}").startswith("⚠")


def test_folder_conflict_asks_then_resolves(backend: Any) -> None:
    backend.startRip("burst")
    wait_until(lambda: prop(backend, "state") == "done", timeout=60)
    first = Path(prop(backend, "results")["folder"])
    asked: list[str] = []
    backend.folderConflict.connect(asked.append)
    backend.startRip("burst")
    assert asked == [str(first)] and prop(backend, "state") == "done"
    backend.resolveConflict("suffix")
    wait_until(
        lambda: (
            prop(backend, "state") == "done" and prop(backend, "results")["folder"] != str(first)
        ),
        timeout=60,
    )
    assert prop(backend, "results")["folder"].endswith("(2)")


def test_settings_persist(backend: Any) -> None:
    backend.setSetting("quality", "medium")
    backend.setSetting("flac_level", 5)
    backend.setSetting("quality", "bogus")  # rejected by validation
    backend.setSetting("no_such_key", 1)
    s = prop(backend, "settings")
    assert s["quality"] == "medium"  # "bogus" is ignored: the last good choice stays
    from discproof.config.settings import load_settings
    from discproof.engine.profile import Quality

    saved = load_settings(backend._settings_file)
    assert saved.flac_level == 5 and saved.quality is Quality.MEDIUM


def test_release_choice(qapp: object) -> None:
    from dataclasses import replace

    from discproof.ui.backend.controller import Backend
    from discproof.ui.backend.demo import demo_backend_kwargs

    kw = demo_backend_kwargs(speed=0)
    first = replace(kw["metadata"].release, exact=False)
    second = replace(
        first, title="Estuary Sessions (Deluxe)", tracks=[replace(t) for t in first.tracks]
    )
    kw["metadata"].search_musicbrainz = lambda toc: ([first, second], [])
    backend = Backend(**kw)
    asked: list[bool] = []
    backend.chooseReleaseRequested.connect(lambda: asked.append(True))
    backend.refreshDrives()
    wait_until(lambda: prop(backend, "needsChoice") and asked)
    backend.chooseRelease(1)
    assert prop(backend, "album")["title"] == "Estuary Sessions (Deluxe)"
    assert not prop(backend, "needsChoice")


def test_drive_wizard_saves_profile(backend: Any) -> None:
    from discproof.ui.backend.wizard import DriveWizard

    w = DriveWizard(backend)
    w.start()
    wait_until(
        lambda: w.property("status")["hasResult"] or w.property("status")["error"], timeout=60
    )
    st = w.property("status")
    assert st["hasResult"], st["error"]
    w.setOffset(6)
    assert w.save()
    profile = prop(backend, "driveProfile")
    assert profile["configured"] and profile["offset"] == 6 and profile["offsetSource"] == "manual"
    rec = backend.store.get("DEMO", "Virtual CD-ROM", "1.0")
    assert rec is not None and rec.features_tested


def test_eject_keeps_results_until_next_disc(backend: Any) -> None:
    backend.startRip("burst")
    wait_until(lambda: prop(backend, "state") == "done", timeout=60)
    backend._ejected()
    assert prop(backend, "state") == "done" and prop(backend, "results")["visible"]
    assert not prop(backend, "discPresent")
    backend.loadDisc()
    wait_until(
        lambda: prop(backend, "state") == "ready" and not prop(backend, "results")["visible"]
    )


def test_sector_map_widens_single_bad_sector(qapp: object) -> None:
    from discproof.engine.events import SectorStatus
    from discproof.ui.backend.images import COLORS, SUSPICIOUS, SectorMaps

    maps = SectorMaps()
    maps.reset({1: 10000})
    maps.mark(1, 0, [SectorStatus.OK] * 10000)
    maps.mark(1, 5000, [SectorStatus.SUSPICIOUS])
    assert not maps.mark(2, 0, [SectorStatus.OK])  # no map for track 2
    img = maps.render(1, 200, 2)
    red = [
        x for x in range(200) if img.pixelColor(x, 0).name().upper() == COLORS[SUSPICIOUS].upper()
    ]
    assert len(red) >= 3 and 98 <= red[0] <= 100


def slow_backend(tmp_path: Path, *, isrcs: dict[int, str], cdtext=None):  # type: ignore[no-untyped-def]
    import time as _time

    from discproof.ui.backend.controller import Backend
    from discproof.ui.backend.demo import demo_backend_kwargs

    kw = demo_backend_kwargs(speed=0)
    session = kw["drive_factory"]("x")
    calls: list[int] = []

    def read_isrc(track: int) -> str | None:
        calls.append(track)
        _time.sleep(0.05)
        return isrcs.get(track)

    def read_cdtext():  # type: ignore[no-untyped-def]
        _time.sleep(0.3)
        return cdtext

    session.read_isrc = read_isrc
    session.read_cdtext = read_cdtext
    b = Backend(**kw)
    return b, calls


def test_disc_shows_before_slow_reads_finish(qapp: object, tmp_path: Path) -> None:
    b, calls = slow_backend(
        tmp_path, isrcs={1: "GBAAA0100001", 2: "GBAAA0100002", 5: "GBAAA0100005"}
    )
    b.refreshDrives()
    wait_until(lambda: b.property("album").get("present") is True, timeout=5)
    assert calls == []  # ISRCs not read yet: CD-Text comes first and takes 0.3 s
    wait_until(lambda: len(calls) == 8 and b.disc is not None and 5 in b.disc.isrcs)
    wait_until(
        lambda: b._release is not None and b._release.tracks[4].isrcs[:1] == ("GBAAA0100005",)
    )


def test_isrc_probe_stops_when_first_tracks_have_none(qapp: object, tmp_path: Path) -> None:
    b, calls = slow_backend(tmp_path, isrcs={})
    b.refreshDrives()
    wait_until(lambda: b.property("state") == "ready" and len(calls) >= 2)
    import time as _time

    _time.sleep(0.4)
    assert calls == [1, 2]


def test_unconfigured_drive_uses_drive_list_offset(qapp: object, tmp_path: Path) -> None:
    from discproof.ui.backend.controller import Backend
    from discproof.ui.backend.demo import demo_backend_kwargs
    from discproof.verify.offsets import DriveOffsetEntry

    kw = demo_backend_kwargs(speed=0)
    kw["offset_list"] = lambda: [DriveOffsetEntry("DEMO", "Virtual CD-ROM", 6, 99, 100)]
    b = Backend(**kw)
    b.refreshDrives()
    wait_until(lambda: b.property("driveProfile").get("offsetSource") == "accuraterip-list")
    profile = b.property("driveProfile")
    assert profile["offset"] == 6 and not profile["configured"]
    rec = b.store.get("DEMO", "Virtual CD-ROM", "1.0")
    assert rec is not None and rec.profile.read_offset == 6  # saved


def test_cancel_during_gap_detection(qapp: object, tmp_path: Path) -> None:
    import time as _time

    from discproof.ui.backend.controller import Backend
    from discproof.ui.backend.demo import demo_backend_kwargs

    kw = demo_backend_kwargs(speed=0)
    session = kw["drive_factory"]("x")
    real = session.read_cd

    def slow(lba, count, **k):  # type: ignore[no-untyped-def]
        if k.get("subq"):
            _time.sleep(0.02)  # make gap detection take a while
        return real(lba, count, **k)

    session.read_cd = slow
    b = Backend(**kw)
    b.refreshDrives()
    wait_until(lambda: b.property("state") == "ready" and b.property("coverUrl") != "")
    b.startRip("")
    wait_until(lambda: b.property("rip").get("pass") == "gaps")
    b.cancelRip()
    wait_until(lambda: b.property("state") == "ready")
    assert b.property("message") == "Rip cancelled"
    assert not b.property("results")["visible"]


def cdtext_sample():  # type: ignore[no-untyped-def]
    from discproof.drive.cdtext import CdText, CdTextEntry

    return CdText(
        album=CdTextEntry(title="From CD-Text", performer="Someone"),
        tracks={1: CdTextEntry(title="One")},
    )


def offline_metadata(kw: dict[str, Any], *, delay: float) -> None:
    """Nothing is found online; MusicBrainz takes ``delay`` seconds to say so."""
    import time as _time

    def search_musicbrainz(toc):  # type: ignore[no-untyped-def]
        _time.sleep(delay)
        return [], []

    kw["metadata"].search_musicbrainz = search_musicbrainz
    kw["metadata"].search_discogs = lambda query: (None, [])
    kw["metadata"].cover = lambda release: None


def test_cdtext_read_during_a_slow_lookup_is_kept(qapp: object, tmp_path: Path) -> None:
    """CD-Text arrives (0.3 s) while the online lookup is still running (1 s)."""
    import time as _time

    from discproof.ui.backend.controller import Backend
    from discproof.ui.backend.demo import demo_backend_kwargs

    kw = demo_backend_kwargs(speed=0)
    session = kw["drive_factory"]("x")
    session.read_cdtext = lambda: (_time.sleep(0.3), cdtext_sample())[1]
    session.read_isrc = lambda track: None
    offline_metadata(kw, delay=1.0)
    b = Backend(**kw)
    b.refreshDrives()
    wait_until(lambda: b.property("album").get("present") is True)
    _time.sleep(1.5)  # CD-Text and the lookup have both answered by now
    wait_until(lambda: b.property("state") == "ready")
    assert b.property("album")["title"] == "From CD-Text"
    assert b.property("album")["source"] == "CD-Text"
    assert b.tracks.rows[0].title == "One"
    assert b.property("message") == "Not found online — using CD-Text"


def test_edits_made_during_the_lookup_survive_it(qapp: object, tmp_path: Path) -> None:
    import time as _time

    from discproof.ui.backend.controller import Backend
    from discproof.ui.backend.demo import demo_backend_kwargs

    kw = demo_backend_kwargs(speed=0)
    session = kw["drive_factory"]("x")
    session.read_isrc = lambda track: None
    real = kw["metadata"].search_musicbrainz

    def slow(toc):  # type: ignore[no-untyped-def]
        _time.sleep(0.6)
        return real(toc)

    kw["metadata"].search_musicbrainz = slow
    b = Backend(**kw)
    b.refreshDrives()
    wait_until(lambda: b.property("album").get("present") is True)
    b.setAlbumField("title", "Typed by hand")
    # The online match arrives and is offered in the chooser...
    wait_until(lambda: any("Estuary Sessions" in r["title"] for r in b.property("releases")))
    # ...but does not replace what the user typed.
    assert b.property("album")["title"] == "Typed by hand"


def test_cdtext_alone_does_not_auto_rip(qapp: object, tmp_path: Path) -> None:
    import time as _time

    from discproof.ui.backend.controller import Backend
    from discproof.ui.backend.demo import demo_backend_kwargs

    kw = demo_backend_kwargs(speed=0)
    session = kw["drive_factory"]("x")
    session.read_cdtext = cdtext_sample
    session.read_isrc = lambda track: None
    offline_metadata(kw, delay=0.5)  # CD-Text is read before the lookup answers
    b = Backend(**kw)
    b.setSetting("auto_rip", True)
    b.refreshDrives()
    wait_until(lambda: b.property("album").get("title") == "From CD-Text", timeout=10)
    wait_until(lambda: b.property("state") != "lookup")
    _time.sleep(0.3)
    assert not b.property("rip")["active"]
    assert b.property("state") == "ready"


def test_drive_setup_never_shares_the_drive_with_the_isrc_reader(
    qapp: object, tmp_path: Path
) -> None:
    """The wizard starts while ISRCs are still being read (slow on discs without
    them). Their commands must not interleave with the wizard's cache tests."""
    import threading as _threading
    import time as _time

    from discproof.ui.backend.controller import Backend
    from discproof.ui.backend.demo import demo_backend_kwargs
    from discproof.ui.backend.wizard import DriveWizard

    kw = demo_backend_kwargs(speed=0)
    session = kw["drive_factory"]("x")
    busy = {"now": 0, "most": 0}
    guard = _threading.Lock()

    def counted(fn):  # type: ignore[no-untyped-def]
        def call(*a, **k):  # type: ignore[no-untyped-def]
            with guard:
                busy["now"] += 1
                busy["most"] = max(busy["most"], busy["now"])
            try:
                return fn(*a, **k)
            finally:
                with guard:
                    busy["now"] -= 1

        return call

    reading = _threading.Event()

    def slow_isrc(track: int) -> None:
        reading.set()
        _time.sleep(0.3)  # no ISRC on this disc: the drive scans the sub-channel

    session.read_isrc = counted(slow_isrc)
    session.read_cd = counted(session.read_cd)
    b = Backend(**kw)
    b.refreshDrives()
    wait_until(lambda: b.property("discPresent") is True)
    assert reading.wait(5)
    w = DriveWizard(b)
    w.start()
    wait_until(
        lambda: w.property("status")["hasResult"] or w.property("status")["error"], timeout=60
    )
    assert w.property("status")["hasResult"], w.property("status")["error"]
    assert busy["most"] == 1


def test_cdtext_read_before_drive_setup_interrupts_is_kept(qapp: object, tmp_path: Path) -> None:
    """Drive setup stops the background reader, but what it already read is still used
    (and identification, which waits for CD-Text before trying Discogs, goes on)."""
    import threading as _threading
    import time as _time

    from discproof.ui.backend.controller import Backend
    from discproof.ui.backend.demo import demo_backend_kwargs
    from discproof.ui.backend.wizard import DriveWizard

    kw = demo_backend_kwargs(speed=0)
    session = kw["drive_factory"]("x")
    reading = _threading.Event()

    def slow_cdtext():  # type: ignore[no-untyped-def]
        reading.set()
        _time.sleep(1.0)
        return cdtext_sample()

    session.read_cdtext = slow_cdtext
    session.read_isrc = lambda track: None
    offline_metadata(kw, delay=0.0)
    b = Backend(**kw)
    b.refreshDrives()
    assert reading.wait(5)
    wait_until(lambda: b.property("discPresent") is True)
    w = DriveWizard(b)
    w.start()  # interrupts the reader while CD-Text is being read
    wait_until(
        lambda: w.property("status")["hasResult"] or w.property("status")["error"], timeout=60
    )
    assert w.property("status")["hasResult"], w.property("status")["error"]
    wait_until(lambda: b.property("album").get("title") == "From CD-Text", timeout=10)


def test_user_guide_is_bundled_and_current() -> None:
    """The User guide button opens the bundled page; it must exist and hold every chapter.
    After changing docs/user, rebuild it: tools/build_manual.py --package."""
    import re

    from discproof.help import GUIDE, guide_url

    assert GUIDE.is_file(), "run: .venv/bin/python tools/build_manual.py --package"
    assert guide_url() == GUIDE.as_uri()
    html = GUIDE.read_text(encoding="utf-8")
    docs = Path(__file__).resolve().parents[2] / "docs" / "user"
    for chapter in sorted(docs.glob("[0-9][0-9]-*.md")):
        title = re.search(r"^# (.+)$", chapter.read_text(encoding="utf-8"), re.M)
        assert title and f">{title.group(1)}<" in html, f"{chapter.name} isn't in the bundled guide"


def test_open_guide_opens_the_bundled_file(backend: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from PySide6.QtGui import QDesktopServices

    from discproof.help import GUIDE

    opened: list[str] = []

    def fake_open(url: Any) -> bool:
        opened.append(url.toString())
        return True

    monkeypatch.setattr(QDesktopServices, "openUrl", fake_open)
    backend.openGuide()
    assert opened == [GUIDE.as_uri()]


def test_report_bug_opens_the_prefilled_form(backend: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from PySide6.QtGui import QDesktopServices

    from discproof import __version__

    opened: list[str] = []

    def fake_open(url: Any) -> bool:
        opened.append(url.toString())
        return True

    monkeypatch.setattr(QDesktopServices, "openUrl", fake_open)
    backend.reportBug()
    assert len(opened) == 1
    assert opened[0].startswith(
        "https://github.com/DiscProof/discproof/issues/new?template=bug.yml&"
    )
    assert f"version={__version__}" in opened[0]
