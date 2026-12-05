#!/usr/bin/env python3
"""Print one release's notes from the AppStream metainfo as Markdown, for the GitHub release.

    python3 packaging/release_notes.py 0.1.0 > notes.md

The metainfo's <releases> list is the one place release notes are written: software
centres show it, and the release workflow publishes the same text on GitHub. Exits
with an error if the version has no entry, so a release can't go out without notes.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

METAINFO = (
    Path(__file__).resolve().parents[1]
    / "src/discproof/ui/desktop/io.github.discproof.DiscProof.metainfo.xml"
)


def _text(el: ET.Element) -> str:
    return " ".join("".join(el.itertext()).split())


def notes(version: str, metainfo: Path = METAINFO) -> str:
    root = ET.parse(metainfo).getroot()
    release = root.find(f"releases/release[@version='{version}']")
    if release is None:
        raise SystemExit(f'release_notes: no <release version="{version}"> in {metainfo.name}')
    description = release.find("description")
    if description is None:
        raise SystemExit(f"release_notes: release {version} has no <description>")
    blocks = []
    for el in description:
        if el.tag == "p":
            blocks.append(_text(el))
        elif el.tag in ("ul", "ol"):
            marker = "-" if el.tag == "ul" else "1."
            blocks.append("\n".join(f"{marker} {_text(li)}" for li in el.findall("li")))
    return "\n\n".join(blocks) + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.stdout.write(notes(sys.argv[1]))
