"""Online searches and cover selection over recorded responses, and Identification fed
with what they find."""

from __future__ import annotations

import httpx
from mockweb import DISC_ID, EXAMPLE_TOC, RELEASE, MockWeb, png

from discproof.drive.cdtext import CdText, CdTextEntry
from discproof.metadata.identify import DiscIdentification, DiscogsQuery
from discproof.metadata.model import ReleaseMeta, Source, TrackMeta
from discproof.metadata.service import MetadataService


def service(*routes, **kw) -> tuple[MetadataService, MockWeb]:  # type: ignore[no-untyped-def]
    mock = MockWeb(*routes)
    return MetadataService(mock.web, **kw), mock


def mb_down(request: httpx.Request) -> httpx.Response | None:
    return httpx.Response(500) if request.url.host == "musicbrainz.org" else None


def mb_unknown(request: httpx.Request) -> httpx.Response | None:
    return httpx.Response(404) if request.url.host == "musicbrainz.org" else None


def cdtext() -> CdText:
    return CdText(
        album=CdTextEntry(title="Ettella Diamant", performer="Ettella Diamant"),
        tracks={
            1: CdTextEntry(title="Rysperdal Gstp"),
            2: CdTextEntry(title="Nicotine", performer="Guest"),
        },
    )


def test_exact_musicbrainz_match_is_preselected() -> None:
    svc, mock = service()
    releases, errors = svc.search_musicbrainz(EXAMPLE_TOC)
    assert [r.release_id for r in releases] == [RELEASE] and not errors
    assert all(u.startswith("https://musicbrainz.org/") for u in mock.urls())  # no Discogs
    u = DiscIdentification(EXAMPLE_TOC).add_musicbrainz(releases, errors)
    assert u.release.release_id == RELEASE and u.auto_rip and u.discogs is None


def test_fuzzy_matches_need_a_choice_unless_mcn_decides() -> None:
    def only_toc(request: httpx.Request) -> httpx.Response | None:
        if f"/discid/{DISC_ID}" in str(request.url):
            return httpx.Response(404)
        return None

    svc, _ = service(only_toc)
    releases, _ = svc.search_musicbrainz(EXAMPLE_TOC)
    assert len(releases) == 2
    # The listed disc ID makes one of them exact even though it came from the TOC search.
    assert releases[0].exact
    u = DiscIdentification(EXAMPLE_TOC).add_musicbrainz(releases, [])
    assert u.index == 0 and not u.needs_choice
    u = DiscIdentification(EXAMPLE_TOC, mcn="0858601020041").add_musicbrainz(releases, [])
    assert u.index == 0  # no barcode matches


def test_musicbrainz_down_falls_back_to_discogs_by_mcn() -> None:
    svc, mock = service(mb_down)
    releases, errors = svc.search_musicbrainz(EXAMPLE_TOC)
    assert releases == [] and errors[0].startswith("MusicBrainz:")
    ident = DiscIdentification(EXAMPLE_TOC, mcn="8586010200415")
    ident.add_musicbrainz(releases, errors)
    query = ident.add_cdtext(None).discogs
    assert query == DiscogsQuery(6, "8586010200415", None, None)
    found, errs = svc.search_discogs(query)
    assert found is not None and found.source is Source.DISCOGS and not errs
    assert any("api.discogs.com" in u for u in mock.urls())
    u = ident.add_discogs(found, errs)
    assert u.release.source is Source.DISCOGS and u.auto_rip
    assert u.message is not None and u.message.startswith("MusicBrainz:")


def test_discogs_turned_off_searches_nothing() -> None:
    svc, mock = service(use_discogs=False)
    assert svc.search_discogs(DiscogsQuery(6, "8586010200415", None, None)) == (None, [])
    assert mock.urls() == []


def test_unknown_everywhere_uses_cdtext() -> None:
    svc, _ = service(mb_unknown)
    ident = DiscIdentification(EXAMPLE_TOC)
    ident.add_musicbrainz(*svc.search_musicbrainz(EXAMPLE_TOC))
    ident.add_cdtext(cdtext())
    [r] = ident.add_discogs(None, []).releases
    assert r.source is Source.CDTEXT
    assert (r.title, r.artist) == ("Ettella Diamant", "Ettella Diamant")
    assert [t.title for t in r.tracks][:2] == ["Rysperdal Gstp", "Nicotine"]
    assert [t.artist for t in r.tracks][:2] == ["Ettella Diamant", "Guest"]
    assert len(r.tracks) == 6 and r.tracks[5].title == ""


def test_nothing_known_gives_editable_blank() -> None:
    ident = DiscIdentification(EXAMPLE_TOC)
    ident.add_musicbrainz([], [])
    ident.add_cdtext(None)
    [r] = ident.add_discogs(None, []).releases
    assert r.source is Source.MANUAL
    assert [t.title for t in r.tracks] == [f"Track {n:02d}" for n in range(1, 7)]


def test_cover_from_cover_art_archive() -> None:
    svc, _ = service()
    release = svc.search_musicbrainz(EXAMPLE_TOC)[0][0]
    cover = svc.cover(release)
    assert cover is not None and (cover.width, cover.embed_width) == (1200, 1000)
    assert cover.source_url and cover.source_url.endswith("-1200.jpg")


def test_cover_falls_back_to_discogs_images() -> None:
    def no_caa(request: httpx.Request) -> httpx.Response | None:
        if request.url.host == "coverartarchive.org":
            return httpx.Response(404)
        if request.url.host == "i.discogs.com":
            return httpx.Response(200, content=png(600, 600))
        return None

    svc, _ = service(no_caa)
    release = svc.search_musicbrainz(EXAMPLE_TOC)[0][0]
    cover = svc.cover(release)
    assert cover is not None and cover.width == 600
    assert cover.source_url and "discogs" in cover.source_url


def test_no_cover_anywhere() -> None:
    svc, _ = service(lambda r: httpx.Response(404))
    manual = ReleaseMeta(Source.MANUAL, "x", "y", [TrackMeta(1, "a", "b")])
    assert svc.cover(manual) is None
