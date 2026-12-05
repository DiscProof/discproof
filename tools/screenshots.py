"""Take the user manual's screenshots from the built-in demo disc, without showing a window.

    .venv/bin/python tools/screenshots.py            # → docs/user/images/*.png
    .venv/bin/python tools/screenshots.py --only main-window settings-output
    .venv/bin/python tools/screenshots.py --only store-results   # → packaging/screenshots/

Each shot starts the real UI on the demo drive (`discproof --demo`: a simulated disc with invented
album details, a
throwaway library and settings, no network), drives it to one state, and saves a cropped PNG at 2×
for sharp text on
high-DPI screens. Crops come from the QML items' own geometry, so they follow layout changes: rerun
this script after
a UI change and review the images.

Ported in spirit from Trailhead's tools/screenshots.py; the manuals share one look.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_SCALE_FACTOR"] = os.environ.get("SHOT_SCALE", "2")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QObject, QRectF, QTimer  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickItem  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from discproof import __version__  # noqa: E402
from discproof.ui.backend import demo  # noqa: E402

OUT = ROOT / "docs" / "user" / "images"
#: Software-centre screenshots (AppStream metainfo): whole windows, apart from the manual's.
STORE_OUT = ROOT / "packaging" / "screenshots"
WINDOW = (1280, 800)
SHOTS: dict[str, Callable[[Session], None]] = {}


def shot(name: str):
    def deco(fn):
        SHOTS[name] = fn
        return fn

    return deco


# ----------------------------------------------------------------------------------------------
# helpers
def pump(seconds: float = 0.3) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)


def wait_for(cond: Callable[[], bool], timeout: float = 60.0, what: str = "a state") -> None:
    end = time.monotonic() + timeout
    while not cond():
        if time.monotonic() > end:
            raise SystemExit(f"screenshots: timed out waiting for {what}")
        QApplication.processEvents()
        time.sleep(0.02)


class Session:
    """The main window on a fresh demo drive, library and settings."""

    def __init__(
        self, *, speed: float = 0.0, library: str = "", metadata=None, clean: bool = False
    ) -> None:
        from discproof.app import ICON_PATH, QML_DIR, STYLE  # noqa: F401
        from discproof.ui.backend.controller import Backend
        from discproof.ui.backend.images import SectorMapProvider
        from discproof.ui.backend.theme import IconProvider
        from discproof.ui.backend.wizard import DriveWizard

        kwargs = demo.demo_backend_kwargs(speed=speed)
        self.drive = typical_drive(kwargs, clean=clean)
        path: Path = kwargs["settings_file"]
        if (
            not library
        ):  # rips go to a short, readable path; the demo's own is a random temporary folder
            library = claim_demo_library().as_posix()
        if library:  # a typical library path to show in Settings; nothing is ripped there
            text = re.sub(
                r'^library = ".*"$',
                f'library = "{library}"',
                path.read_text(encoding="utf-8"),
                flags=re.M,
            )
            text = re.sub(
                r"^(notify|eject_when_done) = .*\n", "", text, flags=re.M
            )  # show the defaults
            path.write_text(text, encoding="utf-8")
        if metadata is not None:
            kwargs["metadata"] = metadata
        self.library = Path(kwargs["settings_file"]).parent / "Music"
        self.backend = Backend(**kwargs)
        self._check_private(path)
        self.wizard = DriveWizard(self.backend)
        self.engine = QQmlApplicationEngine()
        self.engine.addImportPath(str(QML_DIR))
        self.icons = IconProvider()
        self.maps = SectorMapProvider(self.backend.sector_maps)
        self.engine.addImageProvider("icon", self.icons)
        self.engine.addImageProvider("cover", self.backend.cover_provider)
        self.engine.addImageProvider("sectormap", self.maps)
        ctx = self.engine.rootContext()
        ctx.setContextProperty("pacMonoFamily", MONO)
        ctx.setContextProperty("backend", self.backend)
        ctx.setContextProperty("wizard", self.wizard)
        self.engine.setInitialProperties({"appVersion": __version__})
        self.engine.load(QML_DIR / "Main.qml")
        if not self.engine.rootObjects():
            raise SystemExit("screenshots: the QML failed to load")
        self.win = self.engine.rootObjects()[0]
        self.win.setProperty("width", WINDOW[0])
        self.win.setProperty("height", WINDOW[1])
        pump(0.5)

    @staticmethod
    def _check_private(settings_file: Path) -> None:
        """Never show the real home folder: a settings file the app can't read falls back to
        ~/Music."""
        from discproof.config.settings import load_settings

        loaded = str(load_settings(settings_file).library)
        if loaded.startswith(str(Path.home())):
            raise SystemExit(f"screenshots: the demo settings didn't load (library {loaded})")

    def state(self) -> str:
        return str(self.backend.property("state"))

    def wait_ready(self) -> None:
        wait_for(
            lambda: self.state() == "ready" and bool(self.backend.property("coverUrl")),
            what="the disc",
        )
        pump(0.6)

    def find(self, type_name: str) -> QObject:
        """The first object in the window whose QML type is `type_name` (e.g. "RipBar")."""
        for o in self.win.findChildren(QObject):
            if o.metaObject().className().split("_QML")[0] == type_name:
                return o
        raise SystemExit(f"screenshots: no {type_name} in the window")

    def tracks(self) -> list[dict]:
        m = self.backend.tracks
        return [
            m.rows[i].__dict__ if hasattr(m.rows[i], "__dict__") else {"status": m.rows[i].status}
            for i in range(len(m.rows))
        ]

    def rip(self, mode: str = "") -> None:
        self.backend.startRip(mode)

    def close(self) -> None:
        if self.state() == "ripping":  # a mid-rip shot: stop it before the next session
            self.drive.delay = 0
            self.backend.cancelRip()
            wait_for(lambda: self.state() != "ripping", timeout=120, what="the rip to stop")
        for w in self.engine.rootObjects():
            w.setProperty("visible", False)
        pump(0.2)
        self.engine.deleteLater()
        pump(0.2)


DEMO_LIBRARY = Path("/tmp/Music")
MARKER = ".discproof-screenshots"


def claim_demo_library() -> Path:
    """An empty /tmp/Music for this shot's rips, so the results card and dialogs show a short path.
    Only a folder this
    script made (it holds a marker file) is ever emptied."""
    import shutil

    if DEMO_LIBRARY.exists():
        if not (DEMO_LIBRARY / MARKER).exists():
            raise SystemExit(
                f"screenshots: {DEMO_LIBRARY} exists and isn't ours; move it away first"
            )
        shutil.rmtree(DEMO_LIBRARY)
    DEMO_LIBRARY.mkdir()
    (DEMO_LIBRARY / MARKER).touch()
    return DEMO_LIBRARY


def release_demo_library() -> None:
    import shutil

    if (DEMO_LIBRARY / MARKER).exists():
        shutil.rmtree(DEMO_LIBRARY)


def typical_drive(kwargs: dict, *, clean: bool = False):
    """Make the demo drive behave like a common real one: a +6 read offset (listed in the
    AccurateRip drive list
    too) and no audio cache; `clean` leaves out the demo disc's weak and bad sectors.
    Returns the drive session, whose `delay` sets how long each sector
    takes."""
    from discproof.engine.virtual import VirtualDrive
    from discproof.verify.offsets import DriveOffsetEntry

    session = kwargs["drive_factory"](None)
    audio, toc = demo._disc()
    t3, t5 = toc.track(3).start, toc.track(5).start
    session.drive = VirtualDrive(
        audio,
        toc,
        offset=6,
        weak={} if clean else {lba: 0.45 for lba in range(t3 + 900, t3 + 930)},
        bad=frozenset() if clean else {t5 + 2000},
        pregaps=demo.PREGAPS,
        q_lag=1,
        seed=3,
    )
    kwargs["offset_list"] = lambda: [DriveOffsetEntry("DEMO", "Virtual CD-ROM", 6, 1250, 100)]
    return session


def walk(item: QQuickItem):
    """`item` and every item under it in the visual tree."""
    yield item
    for child in item.childItems():
        yield from walk(child)


def popup_items(popup: QObject) -> list[QQuickItem]:
    """Every item shown in a Popup (its visual tree, which QObject.findChildren doesn't follow)."""
    return list(walk(popup.property("background").parentItem()))


def scene_rect(item: QQuickItem, pad: float = 0) -> QRectF:
    r = item.mapRectToScene(QRectF(0, 0, item.width(), item.height()))
    return r.adjusted(-pad, -pad, pad, pad)


def popup_rect(popup: QObject, pad: float = 0) -> QRectF:
    """A Popup's on-screen box: its background item's scene rectangle."""
    bg = popup.property("background")
    return scene_rect(bg, pad)


def grab(s: Session, rect: QRectF | None = None) -> QImage:
    pump(0.4)
    img = s.win.grabWindow()
    scale = float(os.environ["QT_SCALE_FACTOR"])
    if rect is not None:
        r = QRectF(
            rect.x() * scale, rect.y() * scale, rect.width() * scale, rect.height() * scale
        ).toRect()
        img = img.copy(r.intersected(img.rect()))
    return img


def save(img: QImage, name: str, out: Path = OUT) -> None:
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{name}.png"
    if not img.save(str(path)):
        raise SystemExit(f"screenshots: can't write {path}")
    print(f"wrote {path.relative_to(ROOT)} ({img.width()}×{img.height()})")


# ----------------------------------------------------------------------------------------------
# shots
def run_drive_test(s: Session) -> None:
    """The drive test times reads to tell a cache hit from a disc read, so it needs a drive that
    takes time."""
    delay, s.drive.delay = s.drive.delay, 1 / (75 * 12)
    s.wizard.start()
    wait_for(
        lambda: bool(s.wizard.property("status")["hasResult"]), timeout=300, what="the drive test"
    )
    s.drive.delay = delay
    pump(0.5)


def set_up_drive(s: Session) -> None:
    """Run the drive test on the demo drive and save it, as Set up drive → Start → Save would."""
    run_drive_test(s)
    if not s.wizard.save():
        raise SystemExit("screenshots: the drive test didn't save")
    pump(0.5)


def open_popup(s: Session, type_name: str) -> QObject:
    p = s.find(type_name)
    p.metaObject().invokeMethod(p, "open")
    pump(0.8)
    return p


def close_popup(p: QObject) -> None:
    p.metaObject().invokeMethod(p, "close")
    pump(0.4)


def window_shot(s: Session, name: str) -> None:
    save(grab(s), name)


@shot("drive-banner")
def drive_banner(s: Session) -> None:
    """The amber banner over a new drive, and the Set up drive button in it, in the narrowest window
    so the text
    stays readable on the manual's page."""
    s.win.setProperty("width", 980)
    s.wait_ready()
    label = next(
        o
        for o in s.win.findChildren(QQuickItem)
        if "hasn't been set up yet" in str(o.property("text") or "") and o.isVisible()
    )
    banner = label.parentItem().parentItem()  # label → its row → the banner
    save(grab(s, scene_rect(banner, 8)), "drive-banner")


@shot("drive-setup-result")
def drive_setup_result(s: Session) -> None:
    """Set up this drive, after the test: each finding and the read offset, then Save."""
    s.wait_ready()
    p = open_popup(s, "DriveWizardDialog")
    run_drive_test(s)
    save(grab(s, popup_rect(p, 1)), "drive-setup-result")


def settings_sections(s: Session) -> tuple[QObject, dict[str, QRectF]]:
    """The Settings dialog opened tall enough to show every section, and each section's scene
    rectangle."""
    s.win.setProperty("height", 1500)
    pump(0.4)
    p = open_popup(s, "SettingsDialog")
    view = next(
        o for o in popup_items(p) if o.metaObject().className().split("_QML")[0] == "ScrollView"
    )
    column = next(
        o for o in walk(view) if o.metaObject().className().startswith("QQuickColumnLayout")
    )
    view.setProperty(
        "height", column.height() + 4
    )  # every section, no scrolling and no blank space
    pump(0.6)
    heads = [o for o in popup_items(p) if o.metaObject().className().startswith("SectionHeader")]
    box = popup_rect(p)
    tops = sorted((scene_rect(h).top(), h.property("text")) for h in heads)
    rects: dict[str, QRectF] = {}
    for i, (top, title) in enumerate(tops):
        bottom = tops[i + 1][0] if i + 1 < len(tops) else scene_rect(view).bottom()
        rects[title] = QRectF(box.left(), top - 12, box.width(), bottom - top + 4)
    return p, rects


@shot("settings-library")
def settings_library(s: Session) -> None:
    """Settings: the Library and File names sections."""
    s.wait_ready()
    p, rects = settings_sections(s)
    box = popup_rect(p)
    r = QRectF(box.left(), box.top(), box.width(), rects["Ripping"].top() - box.top())
    save(grab(s, r.adjusted(-1, -1, 1, 0)), "settings-library")


@shot("main-window")
def main_window(s: Session) -> None:
    """A disc read and identified on a drive that's set up: the whole window."""
    s.wait_ready()
    set_up_drive(s)
    window_shot(s, "main-window")


@shot("release-dialog")
def release_dialog(s: Session) -> None:
    """Choose the release: two pressings of the same album, told apart by barcode and catalog
    number."""
    wait_for(
        lambda: s.state() in ("ready", "choose") or s.find("ReleaseDialog").property("visible"),
        what="the release choice",
    )
    pump(1.0)
    p = s.find("ReleaseDialog")
    if not p.property("visible"):
        p = open_popup(s, "ReleaseDialog")
    save(grab(s, popup_rect(p, 1)), "release-dialog")


@shot("rip-modes")
def rip_modes(s: Session) -> None:
    """The Rip button's menu: Secure, Paranoid and Burst."""
    s.wait_ready()
    set_up_drive(s)
    bar = s.find("RipBar")
    menu = next(
        o
        for o in bar.findChildren(QObject)
        if o.metaObject().className().split("_QML")[0] in ("Menu", "QQuickMenu")
    )
    menu.metaObject().invokeMethod(menu, "open")
    pump(0.8)
    r = scene_rect(bar).united(popup_rect(menu))
    save(grab(s, r.adjusted(-8, -8, 8, 8)), "rip-modes")


@shot("ripping")
def ripping(s: Session) -> None:
    """A rip in progress: finished tracks verified, track 3 being re-read, the progress bar."""
    s.wait_ready()
    set_up_drive(s)
    s.rip("")
    wait_for(
        lambda: any(r.status == "rereading" for r in s.backend.tracks.rows),
        timeout=180,
        what="a re-read",
    )
    pump(0.5)
    table, bar = s.find("TrackTable"), s.find("RipBar")
    save(grab(s, scene_rect(table).united(scene_rect(bar)).adjusted(-8, -8, 8, 8)), "ripping")


def finished_rip(s: Session) -> None:
    s.wait_ready()
    set_up_drive(s)
    s.rip("")
    wait_for(lambda: s.state() == "done", timeout=300, what="the rip to finish")
    pump(1.0)


@shot("results")
def results(s: Session) -> None:
    """A finished rip: the results card over the track list, one track suspicious."""
    finished_rip(s)
    card, table = s.find("ResultsCard"), s.find("TrackTable")
    save(grab(s, scene_rect(card).united(scene_rect(table)).adjusted(-8, -8, 8, 8)), "results")


@shot("store-results")
def store_results(s: Session) -> None:
    """For software centres: the whole window after a clean rip, every track accurately ripped."""
    finished_rip(s)
    save(grab(s), "results", STORE_OUT)


@shot("rip-log")
def rip_log(s: Session) -> None:
    """The rip log, opened with View log."""
    finished_rip(s)
    p = open_popup(s, "LogDialog")
    save(grab(s, popup_rect(p, 1)), "rip-log")


@shot("conflict-dialog")
def conflict_dialog(s: Session) -> None:
    """The album folder already exists: New folder, Overwrite or Skip."""
    finished_rip(s)
    s.rip("")
    wait_for(
        lambda: bool(s.find("ConflictDialog").property("visible")),
        timeout=30,
        what="the folder conflict",
    )
    pump(0.8)
    save(grab(s, popup_rect(s.find("ConflictDialog"), 1)), "conflict-dialog")


def two_releases():
    """Demo metadata that finds two pressings, so the release choice comes up."""
    from dataclasses import replace

    from discproof.engine.virtual import make_toc

    toc = make_toc([sec * 75 for sec in demo.SECONDS], first_start=0)
    meta = demo.DemoMetadata(toc)
    other = replace(
        meta.release,
        release_id="00000000-0000-4000-8000-000000000002",
        country="US",
        date="2019-05-03",
        catalog_number="NLR 042-US",
        barcode="614427018936",
        exact=True,
    )

    def search(toc_):
        time.sleep(0.2)
        return [meta.release, other], []

    meta.search_musicbrainz = search
    return meta


def main() -> None:
    global MONO
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="shot names (default: all)")
    args = ap.parse_args()
    names = args.only or list(SHOTS)
    from discproof.app import APP_NAME
    from discproof.ui.backend.theme import apply_theme

    QQuickStyle.setStyle("Basic")
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    MONO = apply_theme(app)
    for name in names:
        kwargs = SESSION_ARGS.get(name, dict)()
        s = Session(**kwargs)
        try:
            SHOTS[name](s)
        finally:
            s.close()
            release_demo_library()
    QTimer.singleShot(0, app.quit)
    app.exec()


MONO = ""
LIBRARY = "/home/alex/Music"
SESSION_ARGS: dict[str, Callable[[], dict]] = {
    "settings-library": lambda: {"library": LIBRARY},
    "ripping": lambda: {"speed": 60.0},
    "release-dialog": lambda: {"metadata": two_releases()},
    "store-results": lambda: {"clean": True},
}

if __name__ == "__main__":
    main()
