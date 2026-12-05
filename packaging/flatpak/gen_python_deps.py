#!/usr/bin/env python3
"""Generate python3-deps.json for the Flatpak build.

Flatpak builds run offline, so every Python dependency is listed as a pinned wheel
(URL + sha256) from PyPI. pip's resolver picks them for the sandbox's Python and
for each architecture. PySide6 comes from the io.qt.PySide.BaseApp base instead.

Run it from anywhere after changing dependencies in pyproject.toml:
    python3 packaging/flatpak/gen_python_deps.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("python3-deps.json")
PY = "3.13"  # org.kde.Platform 6.11 (freedesktop 25.08) ships Python 3.13
ARCHES = ("x86_64", "aarch64")
# Builds the app itself inside the sandbox (pip install --no-build-isolation).
BUILD_DEPS = ["hatchling>=1.27"]


def requirements() -> list[str]:
    with (ROOT / "pyproject.toml").open("rb") as f:
        project = tomllib.load(f)["project"]
    return [*project["dependencies"], *BUILD_DEPS]


def resolve(arch: str, reqs: list[str]) -> list[dict[str, object]]:
    """The wheels pip would install for this Python and architecture."""
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp, "report.json")
        cmd = [
            sys.executable, "-m", "pip", "install", "--quiet", "--dry-run",
            "--ignore-installed", "--report", str(report), "--target", str(Path(tmp, "t")),
            "--python-version", PY, "--implementation", "cp",
            "--abi", "cp" + PY.replace(".", ""), "--only-binary=:all:",
            "--platform", f"manylinux_2_28_{arch}", "--platform", f"manylinux_2_17_{arch}",
            "--platform", f"manylinux2014_{arch}",
            *reqs,
        ]  # fmt: skip
        subprocess.run(cmd, check=True)
        return list(json.loads(report.read_text("utf-8"))["install"])


def main() -> int:
    reqs = requirements()
    names: set[str] = set()
    by_url: dict[str, dict[str, object]] = {}
    for arch in ARCHES:
        for item in resolve(arch, reqs):
            names.add(item["metadata"]["name"])
            info = item["download_info"]
            url = info["url"]
            sha = info["archive_info"]["hashes"]["sha256"]
            blank = {"type": "file", "url": url, "sha256": sha, "arches": []}
            entry = by_url.setdefault(url, blank)
            entry["arches"].append(arch)
    sources = []
    for url in sorted(by_url, key=lambda u: u.rsplit("/", 1)[1].lower()):
        entry = by_url[url]
        arches = entry.pop("arches")
        if len(arches) < len(ARCHES):  # platform wheel: only for its architecture
            entry["only-arches"] = arches
        sources.append(entry)
    module = {
        "name": "python3-deps",
        "buildsystem": "simple",
        "build-commands": [
            "pip3 install --prefix=${FLATPAK_DEST} --no-index "
            '--find-links="file://${PWD}" --no-build-isolation '
            + " ".join(sorted(names, key=str.lower))
        ],
        "sources": sources,
    }
    OUT.write_text(json.dumps(module, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(names)} packages, {len(sources)} wheels")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
