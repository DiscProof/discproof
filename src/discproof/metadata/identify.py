"""Identification: which Release is this Disc?

Facts about one disc arrive in any order: CD-Text and ISRCs from the drive, the
MusicBrainz answer, then (only if MusicBrainz knows nothing and CD-Text has been
read) the Discogs answer, plus the user's own choices and edits. A
:class:`DiscIdentification` takes each fact as it arrives and answers with an
:class:`Update`: the Releases on offer, the working copy the user sees and edits,
and what the caller should do next. It does no I/O and no threading.

Rules:

- Until the user edits or chooses, the best Release so far is shown: an online
  match (MusicBrainz or Discogs) beats CD-Text, which beats a blank to fill in.
- After the user edits or chooses, nothing replaces their working copy. New Releases
  are still offered, and ISRCs read from the disc are still added to it.
- Discogs is asked only after MusicBrainz finds nothing and CD-Text has settled, so
  it can search by the CD-Text artist and title.
- Automatic ripping is safe only for an unambiguous online match. The chooser prompt
  and auto-rip each fire at most once per disc.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

from discproof.drive.cdtext import CdText
from discproof.drive.toc import Toc
from discproof.metadata.model import ReleaseMeta, Source, TrackMeta
from discproof.metadata.musicbrainz import preselect

ONLINE = (Source.MUSICBRAINZ, Source.DISCOGS)


def release_from_cdtext(cdtext: CdText | None, toc: Toc) -> ReleaseMeta | None:
    if cdtext is None or cdtext.is_empty:
        return None
    album = cdtext.album
    tracks = []
    for t in toc.audio_tracks:
        entry = cdtext.track(t.number)
        tracks.append(
            TrackMeta(
                number=t.number,
                title=entry.title or "",
                artist=entry.performer or album.performer or "",
                isrcs=(entry.code,) if entry.code else (),
            )
        )
    return ReleaseMeta(
        source=Source.CDTEXT,
        title=album.title or "",
        artist=album.performer or "",
        tracks=tracks,
        genre=cdtext.genre or None,
        barcode=album.code or None,
    )


def blank_release(toc: Toc) -> ReleaseMeta:
    """Placeholder the user fills in by hand."""
    tracks = [TrackMeta(t.number, f"Track {t.number:02d}", "") for t in toc.audio_tracks]
    return ReleaseMeta(Source.MANUAL, "", "", tracks)


@dataclass(frozen=True, slots=True)
class DiscogsQuery:
    track_count: int
    barcode: str | None
    artist: str | None
    title: str | None


@dataclass(frozen=True, slots=True)
class Update:
    #: The Releases on offer in the chooser.
    releases: tuple[ReleaseMeta, ...]
    #: Position of the working copy's Release in ``releases`` (-1: not among them).
    index: int
    #: The working copy: what the user sees, edits and rips.
    release: ReleaseMeta
    #: Several online matches and none stands out: the user should pick one.
    needs_choice: bool
    #: Status for the user once the online answer is in (None: still looking).
    message: str | None
    #: Run this Discogs search and pass the answer to ``add_discogs`` (None: don't).
    discogs: DiscogsQuery | None = None
    #: The working copy is a new Release: rebuild the track list, fetch its cover.
    release_replaced: bool = False
    #: The Releases on offer changed.
    releases_changed: bool = False
    #: Open the chooser now.
    ask_to_choose: bool = False
    #: Safe to start ripping without asking (if the user turned that on).
    auto_rip: bool = False


class DiscIdentification:
    """Identification state for one disc. Not thread-safe: call from one thread."""

    def __init__(self, toc: Toc, mcn: str | None = None) -> None:
        self.toc = toc
        self.mcn = mcn
        self._blank = blank_release(toc)
        self._cdtext: ReleaseMeta | None = None
        self._cdtext_settled = False
        self._isrcs: dict[int, str] = {}
        self._musicbrainz: list[ReleaseMeta] | None = None  # None: not answered yet
        self._discogs: ReleaseMeta | None = None
        self._discogs_state = "idle"  # idle -> asked -> answered
        self._errors: dict[str, list[str]] = {}
        self._touched = False  # the user edited or chose
        self._candidate = self._blank  # the Release the working copy came from
        self._working = copy.deepcopy(self._blank)
        self._asked_to_choose = False
        self._auto_ripped = False

    # ------------------------------------------------------------ facts

    def current(self) -> Update:
        return self._update()

    def add_cdtext(self, cdtext: CdText | None) -> Update:
        """CD-Text from the disc; None when it has none or it could not be read."""
        self._cdtext_settled = True
        self._cdtext = release_from_cdtext(cdtext, self.toc)
        if self._cdtext is not None:
            self._apply_isrcs(self._cdtext)
        return self._advance(releases_changed=self._cdtext is not None)

    def add_isrcs(self, isrcs: dict[int, str]) -> Update:
        """ISRCs read from the disc: authoritative, so they go first."""
        self._isrcs.update(isrcs)
        for r in (*self._releases(), self._working):
            self._apply_isrcs(r)
        return self._update()

    def add_musicbrainz(self, releases: list[ReleaseMeta], errors: list[str]) -> Update:
        """The MusicBrainz answer. A repeated lookup replaces the previous one."""
        self._musicbrainz = list(releases)
        self._errors["musicbrainz"] = list(errors)
        self._discogs, self._discogs_state = None, "idle"
        self._errors.pop("discogs", None)
        for r in self._musicbrainz:
            self._apply_isrcs(r)
        return self._advance(releases_changed=True)

    def add_discogs(self, release: ReleaseMeta | None, errors: list[str]) -> Update:
        self._discogs, self._discogs_state = release, "answered"
        self._errors["discogs"] = list(errors)
        if release is not None:
            self._apply_isrcs(release)
        return self._advance(releases_changed=release is not None)

    # ------------------------------------------------------------ the user

    def choose(self, index: int) -> Update:
        releases = self._releases()
        if not 0 <= index < len(releases):
            return self._update()
        self._touched = True
        self._use(releases[index])
        return self._update(release_replaced=True)

    def edited(self) -> Update:
        """The user changed the working copy: late facts must leave it alone."""
        self._touched = True
        return self._update()

    # ------------------------------------------------------------ internals

    def _online(self) -> list[ReleaseMeta]:
        found = list(self._musicbrainz or [])
        if self._discogs is not None:
            found.append(self._discogs)
        return found

    def _releases(self) -> list[ReleaseMeta]:
        releases = self._online()
        if self._cdtext is not None:
            releases.append(self._cdtext)
        return releases or [self._blank]

    def _lookup_done(self) -> bool:
        if self._musicbrainz is None:
            return False
        return bool(self._musicbrainz) or self._discogs_state == "answered"

    def _preselected(self) -> ReleaseMeta | None:
        """The best Release so far; None when the user must choose between matches."""
        online = self._online()
        if online:
            pick = preselect(online, self.mcn)
            return None if pick is None else online[pick]
        return self._releases()[0]

    def _needs_choice(self) -> bool:
        return not self._touched and self._lookup_done() and self._preselected() is None

    def _advance(self, *, releases_changed: bool) -> Update:
        """Re-pick the shown Release (unless the user has taken over) after a new fact."""
        replaced = False
        if not self._touched:
            best = self._preselected() or self._online()[0]
            if best is not self._candidate:
                self._use(best)
                replaced = True
        query = None
        if self._musicbrainz == [] and self._cdtext_settled and self._discogs_state == "idle":
            self._discogs_state = "asked"
            cd = self._cdtext
            query = DiscogsQuery(
                track_count=len(self.toc.audio_tracks),
                barcode=self.mcn,
                artist=(cd.artist or None) if cd else None,
                title=(cd.title or None) if cd else None,
            )
        ask = self._needs_choice() and not self._asked_to_choose
        self._asked_to_choose |= ask
        auto = (
            self._lookup_done()
            and not self._touched
            and not self._needs_choice()
            and self._candidate.source in ONLINE
            and not self._auto_ripped
        )
        self._auto_ripped |= auto
        return self._update(
            discogs=query,
            release_replaced=replaced,
            releases_changed=releases_changed,
            ask_to_choose=ask,
            auto_rip=auto,
        )

    def _use(self, release: ReleaseMeta) -> None:
        self._candidate = release
        self._working = copy.deepcopy(release)

    def _apply_isrcs(self, release: ReleaseMeta) -> None:
        for t in release.tracks:
            code = self._isrcs.get(t.number)
            if code:
                t.isrcs = (code, *(i for i in t.isrcs if i != code))

    def _message(self) -> str | None:
        if not self._lookup_done():
            return None
        errors = [e for errs in self._errors.values() for e in errs]
        if errors:
            return "; ".join(errors)
        source = self._candidate.source
        if self._touched and source not in ONLINE and self._online():
            return "Found online — choose it from the list to use it"
        if source in ONLINE:
            if self._needs_choice():
                return "Several matches — please choose"
            return "Exact match" if self._candidate.exact else "Possible match — please check"
        if source is Source.CDTEXT:
            return "Not found online — using CD-Text"
        return "Not found online — enter the details by hand"

    def _update(self, **flags: object) -> Update:
        releases = tuple(self._releases())
        index = next((i for i, r in enumerate(releases) if r is self._candidate), -1)
        return Update(
            releases=releases,
            index=index,
            release=self._working,
            needs_choice=self._needs_choice(),
            message=self._message(),
            **flags,  # type: ignore[arg-type]
        )
