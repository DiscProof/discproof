"""Application settings, stored in ``settings.toml`` in the config directory.

The fields are typed; the file (and the UI) see them as plain strings, numbers and
booleans, parsed here in one place. Unknown keys are ignored and unusable values
take their defaults, so the file survives upgrades and hand edits in both
directions. The engine and the output get their own settings from
:meth:`AppSettings.extraction` and :meth:`AppSettings.output`.
"""

from __future__ import annotations

import enum
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import Any

from discproof.config import paths
from discproof.config.tomlw import dumps
from discproof.engine.profile import ExtractionSettings, Mode, Quality
from discproof.output.album import ExistingPolicy, OutputSettings
from discproof.output.naming import DEFAULT_TEMPLATE


class OnExisting(enum.Enum):
    """What to do when the album folder already exists: a policy, or ask each time."""

    ASK = "ask"
    OVERWRITE = "overwrite"
    SUFFIX = "suffix"
    SKIP = "skip"

    @property
    def policy(self) -> ExistingPolicy | None:
        """The policy to rip with; None for ASK (the user answers per rip)."""
        return None if self is OnExisting.ASK else ExistingPolicy(self.value)


class Htoa(enum.Enum):
    """What to do with audio hidden before track 1."""

    DISCARD = "discard"
    TRACK00 = "track00"  # rip it as track 00


Value = str | int | bool


def _text(member: enum.Enum) -> str:
    """How an enum is written: its value, or for Quality (valued by round count) its
    lower-case name."""
    return member.value if isinstance(member.value, str) else member.name.lower()


def _parse(default: object, raw: object) -> object | None:
    """``raw`` (from the file or the UI) as the type of ``default``; None if unusable."""
    if isinstance(default, enum.Enum):
        return next((m for m in type(default) if _text(m) == raw), None)
    if isinstance(default, bool):
        return raw if isinstance(raw, bool) else None
    if isinstance(default, int):
        if isinstance(raw, bool):
            return None
        if isinstance(raw, int):
            return raw
        return int(raw) if isinstance(raw, float) and raw.is_integer() else None
    return raw if isinstance(raw, str) else None


@dataclass(frozen=True, slots=True)
class AppSettings:
    library: str = str(Path.home() / "Music")
    template: str = DEFAULT_TEMPLATE
    disc_subfolders: bool = True  # multi-disc sets: "Disc 1", "Disc 2" subfolders
    mode: Mode = Mode.SECURE
    test_and_copy: bool = False  # secure mode only
    quality: Quality = Quality.HIGH
    flac_level: int = 8
    replaygain: bool = True
    use_musicbrainz: bool = True
    use_discogs: bool = True
    discogs_token: str = ""
    htoa: Htoa = Htoa.DISCARD
    detect_gaps: bool = True  # find pre-gaps (CUE INDEX 00, log) before ripping
    existing: OnExisting = OnExisting.ASK
    eject_when_done: bool = True
    auto_lookup: bool = True
    auto_rip: bool = False  # rip without asking when metadata is unambiguous
    notify: bool = True
    last_drive: str = ""

    # ------------------------------------------------------------ parsing

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> AppSettings:
        """Settings from the file's form; unusable or missing values are defaults."""
        settings = cls()
        for key, raw in data.items():
            settings = settings.with_value(key, raw)
        return settings

    def with_value(self, key: str, raw: object) -> AppSettings:
        """One field changed from its plain form; unchanged if the key is unknown or
        the value unusable. Numbers are clamped and blank paths become defaults."""
        if key not in _FIELDS:
            return self
        value = _parse(getattr(_DEFAULTS, key), raw)
        if value is None:
            return self
        if key == "flac_level" and isinstance(value, int):
            value = min(8, max(0, value))
        elif key in ("template", "library"):
            value = str(value).strip() or getattr(_DEFAULTS, key)
        changes: dict[str, Any] = {key: value}
        return replace(self, **changes)

    def to_dict(self) -> dict[str, Value]:
        """The file's (and the UI's) form: enums as their strings."""
        out: dict[str, Value] = {}
        for f in fields(self):
            v = getattr(self, f.name)
            out[f.name] = _text(v) if isinstance(v, enum.Enum) else v
        return out

    # ------------------------------------------------------------ derived settings

    def extraction(
        self, *, mode: Mode | None = None, tracks: tuple[int, ...] | None = None
    ) -> ExtractionSettings:
        """The engine's settings. ``mode`` overrides the saved one for one rip; burst
        mode never runs a test pass."""
        mode = mode or self.mode
        return ExtractionSettings(
            mode=mode,
            test_and_copy=self.test_and_copy and mode is Mode.SECURE,
            quality=self.quality,
            rip_htoa=self.htoa is Htoa.TRACK00,
            tracks=tracks,
        )

    def output(self, policy: ExistingPolicy) -> OutputSettings:
        """The album writer's settings, with this rip's existing-folder policy."""
        return OutputSettings(
            Path(self.library).expanduser(),
            self.template,
            self.flac_level,
            self.replaygain,
            policy,
            disc_subfolders=self.disc_subfolders,
        )


_DEFAULTS = AppSettings()
_FIELDS = frozenset(f.name for f in fields(AppSettings))


def settings_path() -> Path:
    return paths.config_dir() / "settings.toml"


def load_settings(path: Path | None = None) -> AppSettings:
    path = path or settings_path()
    if not path.exists():
        return AppSettings()
    try:
        with path.open("rb") as f:
            data: dict[str, Any] = tomllib.load(f).get("settings", {})
    except (OSError, tomllib.TOMLDecodeError):
        return AppSettings()
    return AppSettings.from_dict(data)


def save_settings(settings: AppSettings, path: Path | None = None) -> None:
    path = path or settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        "# DiscProof settings (written by the app).\n\n" + dumps({"settings": settings.to_dict()}),
        encoding="utf-8",
    )
    tmp.replace(path)
