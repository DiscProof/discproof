"""Online metadata searches, and cover art.

MusicBrainz is searched by disc ID, then by TOC; Discogs by the disc's MCN barcode,
else the CD-Text artist and album. Which to ask, when, and what to make of the
answers is Identification's business (:mod:`discproof.metadata.identify`).
Cover art: Cover Art Archive (release, then release group) -> Discogs images.
"""

from __future__ import annotations

from discproof.drive.toc import Toc
from discproof.metadata.coverart import Cover, CoverArtArchive, CoverError, prepare_cover
from discproof.metadata.discogs import Discogs
from discproof.metadata.identify import DiscogsQuery
from discproof.metadata.model import ReleaseMeta, Source
from discproof.metadata.musicbrainz import MusicBrainz
from discproof.metadata.web import ResponseCache, Web, WebError


class MetadataService:
    def __init__(
        self,
        web: Web | None = None,
        *,
        discogs_token: str | None = None,
        use_discogs: bool = True,
    ) -> None:
        self.web = web or Web(cache=ResponseCache())
        self.musicbrainz = MusicBrainz(self.web)
        self.caa = CoverArtArchive(self.web)
        self.discogs = Discogs(self.web, discogs_token) if use_discogs else None

    def search_musicbrainz(self, toc: Toc) -> tuple[list[ReleaseMeta], list[str]]:
        """Releases matching the disc (by disc ID, then by TOC), and any error."""
        try:
            return self.musicbrainz.lookup(toc), []
        except WebError as exc:
            return [], [f"MusicBrainz: {exc}"]

    def search_discogs(self, query: DiscogsQuery) -> tuple[ReleaseMeta | None, list[str]]:
        """The Discogs release matching the barcode, else the artist and title; and any
        error. (None, []) when Discogs is turned off."""
        if self.discogs is None:
            return None, []
        try:
            found = self.discogs.find(
                track_count=query.track_count,
                barcode=query.barcode,
                artist=query.artist,
                title=query.title,
            )
        except WebError as exc:
            return None, [f"Discogs: {exc}"]
        return found, []

    def cover(self, release: ReleaseMeta) -> Cover | None:
        """Front cover for the release, prepared for output; None if none found."""
        urls: list[str] = []
        if release.source is Source.MUSICBRAINZ:
            try:
                url = self.caa.front_url(release.release_id, release.release_group_id)
            except WebError:
                url = None
            if url:
                urls.append(url)
            if not urls and self.discogs is not None:
                try:
                    alt = self.discogs.find(
                        track_count=len(release.tracks),
                        barcode=release.barcode,
                        artist=release.artist,
                        title=release.title,
                    )
                except WebError:
                    alt = None
                if alt:
                    urls.extend(alt.image_urls)
        urls.extend(release.image_urls)
        for url in urls:
            try:
                data = self.web.get_bytes(url)
                if data:
                    return prepare_cover(data, url)
            except (WebError, CoverError):
                continue
        return None
