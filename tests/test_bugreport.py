"""Report a bug: the prefilled GitHub bug form."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from discproof.help import bugreport


def test_url_opens_the_bug_form_with_version_and_system() -> None:
    url = bugreport.bug_report_url("1.2.3", "Fedora Linux 45, KDE Plasma 6")
    parts = urlsplit(url)
    assert (parts.netloc, parts.path) == ("github.com", f"/{bugreport.REPO}/issues/new")
    assert parse_qs(parts.query) == {
        "template": ["bug.yml"],
        "version": ["1.2.3"],
        "os": ["Fedora Linux 45, KDE Plasma 6"],
    }


def test_url_fills_in_the_fields_the_form_has() -> None:
    """The query keys must match field ids in the repo's bug form, or GitHub ignores them."""
    form = Path(__file__).resolve().parents[1] / ".github" / "ISSUE_TEMPLATE" / "bug.yml"
    ids = set(re.findall(r"^\s+id:\s*(\S+)\s*$", form.read_text(encoding="utf-8"), re.M))
    query = parse_qs(urlsplit(bugreport.bug_report_url("1", "x")).query)
    assert set(query) - {"template"} <= ids


def test_linux_name_prefers_the_host_and_pretty_name(tmp_path: Path) -> None:
    host, runtime = tmp_path / "host", tmp_path / "runtime"
    runtime.write_text('NAME="KDE Runtime"\nVERSION_ID=6.9\n')
    assert bugreport._linux_name((host, runtime)) == "KDE Runtime 6.9"
    host.write_text(
        'NAME="Fedora Linux"\nVERSION_ID=45\n'
        'PRETTY_NAME="Fedora Linux 45 (KDE Plasma Desktop Edition)"\n'
    )
    assert bugreport._linux_name((host, runtime)) == "Fedora Linux 45 (KDE Plasma Desktop Edition)"
    assert bugreport._linux_name((tmp_path / "missing",)) == ""


def test_desktop_names_plasma_with_its_version(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    monkeypatch.setenv("KDE_SESSION_VERSION", "6")
    assert bugreport._desktop() == "KDE Plasma 6"
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "GNOME:GNOME-Classic")
    assert bugreport._desktop() == "GNOME"
    monkeypatch.delenv("XDG_CURRENT_DESKTOP")
    assert bugreport._desktop() == ""


@pytest.mark.parametrize(
    ("version", "expected"),
    [("10.0.26100", "Windows 11 (build 26100)"), ("10.0.19045", "Windows 10 (build 19045)")],
)
def test_windows_tells_11_from_10_by_build(
    monkeypatch: pytest.MonkeyPatch, version: str, expected: str
) -> None:
    monkeypatch.setattr(bugreport.platform, "version", lambda: version)
    monkeypatch.setattr(bugreport.platform, "release", lambda: "10")
    assert bugreport._windows() == expected
