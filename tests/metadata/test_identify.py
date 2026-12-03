"""Identification: facts about one disc, in any order, through DiscIdentification alone."""

from __future__ import annotations

from discproof.drive.cdtext import CdText, CdTextEntry
from discproof.engine.virtual import make_toc
from discproof.metadata.identify import DiscIdentification, DiscogsQuery
from discproof.metadata.model import ReleaseMeta, Source, TrackMeta

TOC = make_toc([300, 300, 300])


def online(title: str, *, exact: bool = True, source: Source = Source.MUSICBRAINZ, barcode=None):  # type: ignore[no-untyped-def]
    tracks = [TrackMeta(n, f"{title} {n}", "Band") for n in (1, 2, 3)]
    return ReleaseMeta(source, title, "Band", tracks, exact=exact, barcode=barcode)


def cdtext() -> CdText:
    return CdText(
        album=CdTextEntry(title="Disc Title", performer="Disc Artist"),
        tracks={1: CdTextEntry(title="One")},
    )


def test_exact_musicbrainz_match_is_shown_and_auto_rips_once() -> None:
    ident = DiscIdentification(TOC)
    u = ident.add_musicbrainz([online("Album")], [])
    assert u.release.title == "Album" and u.release_replaced
    assert u.auto_rip and not u.needs_choice and u.message == "Exact match"
    again = ident.add_musicbrainz([online("Album")], [])  # "Look up" pressed again
    assert not again.auto_rip


def test_nothing_shown_as_found_until_the_lookup_answers() -> None:
    u = DiscIdentification(TOC).current()
    assert u.release.source is Source.MANUAL and u.message is None and not u.auto_rip


def test_discogs_waits_for_cdtext_then_searches_by_it() -> None:
    ident = DiscIdentification(TOC, mcn="0075994542423")
    u = ident.add_musicbrainz([], [])
    assert u.discogs is None and u.message is None  # CD-Text not read yet
    u = ident.add_cdtext(cdtext())
    assert u.discogs == DiscogsQuery(3, "0075994542423", "Disc Artist", "Disc Title")
    assert u.release.title == "Disc Title"
    u = ident.add_discogs(None, [])
    assert u.release.source is Source.CDTEXT
    assert u.message == "Not found online — using CD-Text"
    assert not u.auto_rip  # CD-Text alone is not safe to rip unattended


def test_cdtext_before_musicbrainz_still_lets_discogs_search() -> None:
    ident = DiscIdentification(TOC)
    assert ident.add_cdtext(cdtext()).discogs is None  # MusicBrainz first
    u = ident.add_musicbrainz([], [])
    assert u.discogs is not None and u.discogs.title == "Disc Title"


def test_disc_without_cdtext_searches_discogs_by_barcode_only() -> None:
    ident = DiscIdentification(TOC, mcn="0075994542423")
    ident.add_musicbrainz([], [])
    u = ident.add_cdtext(None)
    assert u.discogs == DiscogsQuery(3, "0075994542423", None, None)


def test_late_cdtext_survives_an_empty_online_answer() -> None:
    """The race the Backend used to lose: CD-Text lands while the lookup runs."""
    ident = DiscIdentification(TOC)
    ident.add_cdtext(cdtext())
    ident.add_musicbrainz([], [])
    u = ident.add_discogs(None, [])
    assert u.release.title == "Disc Title"
    assert [r.source for r in u.releases] == [Source.CDTEXT]


def test_discogs_match_is_shown_and_may_auto_rip() -> None:
    ident = DiscIdentification(TOC)
    ident.add_musicbrainz([], [])
    ident.add_cdtext(cdtext())
    u = ident.add_discogs(online("From Discogs", source=Source.DISCOGS), [])
    assert u.release.title == "From Discogs" and u.release_replaced and u.auto_rip
    assert [r.source for r in u.releases] == [Source.DISCOGS, Source.CDTEXT]


def test_nothing_anywhere_gives_a_blank_to_fill_in() -> None:
    ident = DiscIdentification(TOC)
    ident.add_cdtext(None)
    u = ident.add_musicbrainz([], [])
    assert u.discogs is not None
    u = ident.add_discogs(None, [])
    assert u.release.source is Source.MANUAL
    assert u.message == "Not found online — enter the details by hand"


def test_errors_are_reported() -> None:
    ident = DiscIdentification(TOC)
    ident.add_cdtext(None)
    ident.add_musicbrainz([], ["MusicBrainz: timed out"])
    u = ident.add_discogs(None, ["Discogs: 503"])
    assert u.message == "MusicBrainz: timed out; Discogs: 503"


def test_several_fuzzy_matches_ask_once() -> None:
    ident = DiscIdentification(TOC)
    u = ident.add_musicbrainz([online("A", exact=False), online("B", exact=False)], [])
    assert u.needs_choice and u.ask_to_choose and not u.auto_rip
    again = ident.add_musicbrainz([online("A", exact=False), online("B", exact=False)], [])
    assert again.needs_choice and not again.ask_to_choose
    chosen = ident.choose(1)
    assert chosen.release.title == "B" and chosen.release_replaced and not chosen.needs_choice
    assert chosen.index == 1


def test_barcode_matching_the_mcn_decides() -> None:
    ident = DiscIdentification(TOC, mcn="614427018929")
    u = ident.add_musicbrainz(
        [online("A", exact=False), online("B", exact=False, barcode="614427018929")], []
    )
    assert u.release.title == "B" and not u.needs_choice and u.auto_rip


def test_edits_survive_a_late_online_match() -> None:
    ident = DiscIdentification(TOC)
    ident.current().release.title = "Typed by hand"
    ident.edited()
    u = ident.add_musicbrainz([online("Album")], [])
    assert u.release.title == "Typed by hand" and not u.release_replaced
    assert u.releases_changed and [r.title for r in u.releases] == ["Album"]
    assert not u.auto_rip and not u.ask_to_choose
    assert u.message == "Found online — choose it from the list to use it"
    assert ident.choose(0).release.title == "Album"  # the user can still take it


def test_a_choice_is_not_replaced_by_late_cdtext() -> None:
    ident = DiscIdentification(TOC)
    ident.add_musicbrainz([online("A", exact=False), online("B", exact=False)], [])
    ident.choose(1)
    u = ident.add_cdtext(cdtext())
    assert u.release.title == "B" and not u.release_replaced
    assert [r.title for r in u.releases] == ["A", "B", "Disc Title"]


def test_disc_isrcs_go_first_everywhere_even_after_edits() -> None:
    ident = DiscIdentification(TOC)
    ident.edited()
    ident.add_isrcs({2: "GBAAA0100002"})
    u = ident.add_musicbrainz([online("Album")], [])
    assert u.release.tracks[1].isrcs == ("GBAAA0100002",)  # the edited copy
    assert u.releases[0].tracks[1].isrcs == ("GBAAA0100002",)  # the late candidate
