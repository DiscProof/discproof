"""Report a bug: an email to fill in, with the app version and the system already in it.

Only these two are filled in, and the person sees the whole message before sending it.
"""

from __future__ import annotations

import os
import platform
import sys
from pathlib import Path
from urllib.parse import quote

BUG_EMAIL = "bugs@ericstager.com"

_BODY = """\
What happened (with the exact text of any error message):


What you expected:


Steps to make it happen again:


CD drive, if it matters:


How you installed it (RPM, .deb, Flatpak, source):


DiscProof {version}
{system}
"""

# Inside a Flatpak, /etc/os-release describes the runtime; the host's copy is under /run/host.
_OS_RELEASE = (Path("/run/host/os-release"), Path("/etc/os-release"), Path("/usr/lib/os-release"))


def bug_report_url(version: str, system: str | None = None) -> str:
    """A ``mailto:`` link that starts the report, with ``version`` and ``system`` filled in."""
    body = _BODY.format(version=version, system=system_description() if system is None else system)
    body = body.replace("\n", "\r\n")  # the line breaks a mailto: link needs
    subject = quote(f"DiscProof {version}: bug report")
    return f"mailto:{BUG_EMAIL}?subject={subject}&body={quote(body)}"


def system_description() -> str:
    """The operating system and desktop, as a person would write it: "Fedora Linux 45 (KDE Plasma
    Desktop Edition), KDE Plasma 6" or "Windows 11 (build 26100)". Empty if nothing is known."""
    if sys.platform == "win32":
        return _windows()
    parts = [_linux_name() or platform.system()]
    desktop = _desktop()
    if desktop:
        parts.append(desktop)
    return ", ".join(p for p in parts if p)


def _windows() -> str:
    build = platform.version().rsplit(".", 1)[-1]
    # Windows 11 still reports release "10" on older Pythons; build 22000 is the first Windows 11.
    release = "11" if build.isdigit() and int(build) >= 22000 else platform.release()
    return f"Windows {release} (build {build})" if build.isdigit() else f"Windows {release}"


def _linux_name(candidates: tuple[Path, ...] = _OS_RELEASE) -> str:
    for path in candidates:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        fields = {}
        for line in text.splitlines():
            key, sep, value = line.partition("=")
            if sep:
                fields[key.strip()] = value.strip().strip("\"'")
        name = fields.get("PRETTY_NAME") or " ".join(
            filter(None, (fields.get("NAME"), fields.get("VERSION_ID")))
        )
        if name:
            return name
    return ""


def _desktop() -> str:
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")[0]
    if desktop.upper() == "KDE":
        version = os.environ.get("KDE_SESSION_VERSION", "")
        return f"KDE Plasma {version}".strip()
    return desktop
