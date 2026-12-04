"""App settings: typed fields, one parser for the file and the UI, and the engine and
output settings derived from them."""

from __future__ import annotations

from pathlib import Path

import pytest

from discproof.config.settings import (
    AppSettings,
    Htoa,
    OnExisting,
    load_settings,
    save_settings,
)
from discproof.engine.profile import Mode, Quality
from discproof.output.album import ExistingPolicy


def test_defaults_are_typed() -> None:
    s = AppSettings()
    assert s.mode is Mode.SECURE and s.quality is Quality.HIGH
    assert s.existing is OnExisting.ASK and s.htoa is Htoa.DISCARD


def test_file_format_is_unchanged(tmp_path: Path) -> None:
    """Older and newer versions read the same file: enums are stored as before."""
    path = tmp_path / "settings.toml"
    save_settings(AppSettings(mode=Mode.BURST, quality=Quality.MEDIUM, htoa=Htoa.TRACK00), path)
    text = path.read_text()
    for line in ('mode = "burst"', 'quality = "medium"', 'existing = "ask"', 'htoa = "track00"'):
        assert line in text
    assert load_settings(path) == AppSettings(
        mode=Mode.BURST, quality=Quality.MEDIUM, htoa=Htoa.TRACK00
    )


def test_hand_edited_file_falls_back_per_field(tmp_path: Path) -> None:
    path = tmp_path / "settings.toml"
    path.write_text(
        "[settings]\n"
        'mode = "warp"\n'  # unknown: default
        'quality = "low"\n'  # fine
        "flac_level = 12\n"  # clamped
        'replaygain = "yes"\n'  # wrong type: default
        'template = "   "\n'  # blank: default
        "unknown_key = 1\n"  # ignored
    )
    s = load_settings(path)
    d = AppSettings()
    assert s.mode is d.mode and s.quality is Quality.LOW
    assert s.flac_level == 8 and s.replaygain is d.replaygain and s.template == d.template


def test_ui_sees_the_same_strings_as_the_file() -> None:
    d = AppSettings(quality=Quality.LOW).to_dict()
    assert d["mode"] == "secure" and d["quality"] == "low" and d["existing"] == "ask"
    assert d["flac_level"] == 8 and d["replaygain"] is True


@pytest.mark.parametrize(
    ("key", "value", "field", "expected"),
    [
        ("quality", "medium", "quality", Quality.MEDIUM),
        ("mode", "burst", "mode", Mode.BURST),
        ("existing", "skip", "existing", OnExisting.SKIP),
        ("flac_level", 5, "flac_level", 5),
        ("flac_level", 5.0, "flac_level", 5),  # QML numbers arrive as floats
        ("flac_level", 42, "flac_level", 8),  # clamped
        ("replaygain", False, "replaygain", False),
        ("library", "~/Rips", "library", "~/Rips"),
    ],
)
def test_with_value(key: str, value: object, field: str, expected: object) -> None:
    assert getattr(AppSettings().with_value(key, value), field) == expected


@pytest.mark.parametrize(
    ("key", "value"),
    [("quality", "bogus"), ("no_such_key", 1), ("replaygain", "yes"), ("flac_level", True)],
)
def test_with_value_ignores_what_it_cannot_use(key: str, value: object) -> None:
    assert AppSettings().with_value(key, value) == AppSettings()


def test_extraction_settings() -> None:
    s = AppSettings(quality=Quality.MEDIUM, test_and_copy=True, htoa=Htoa.TRACK00)
    e = s.extraction(tracks=(1, 2))
    assert e.mode is Mode.SECURE and e.quality is Quality.MEDIUM
    assert e.test_and_copy and e.rip_htoa and e.tracks == (1, 2)


def test_burst_never_tests_and_copies() -> None:
    s = AppSettings(test_and_copy=True)
    assert not s.extraction(mode=Mode.BURST).test_and_copy
    assert s.extraction().test_and_copy


def test_output_settings() -> None:
    s = AppSettings(library="~/Rips", flac_level=5, replaygain=False, disc_subfolders=False)
    o = s.output(ExistingPolicy.SKIP)
    assert o.library == Path("~/Rips").expanduser()
    assert (o.flac_level, o.replaygain, o.existing, o.disc_subfolders) == (
        5,
        False,
        ExistingPolicy.SKIP,
        False,
    )


def test_ask_has_no_policy_until_the_user_answers() -> None:
    assert OnExisting.ASK.policy is None
    assert OnExisting.SUFFIX.policy is ExistingPolicy.SUFFIX
