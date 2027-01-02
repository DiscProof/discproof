# DiscProof

*Rip it right.* (Formerly Perfect Audio Copy.)

Secure, verified audio CD ripping to FLAC for the Linux desktop (Fedora KDE Plasma first).
It is inspired by Exact Audio Copy: it re-reads and compares sectors, corrects the drive's read offset, verifies rips against AccurateRip, looks up metadata on MusicBrainz and Discogs, and writes Plex-ready album folders.

> **Status:** 0.1.1. All planned v1 features are in place. See [docs/PLAN.md](docs/PLAN.md) for the roadmap and [docs/BUILD_PROMPT.md](docs/BUILD_PROMPT.md) for the full spec.

Source and issues: https://github.com/DiscProof/discproof

Upgrading from Perfect Audio Copy: the `discproof` RPM replaces the `perfect-audio-copy` package, and on
first start the app moves `~/.config`, `~/.local/share` and `~/.cache/perfect-audio-copy` to `discproof`
(only when the new folder doesn't exist yet). The commands are now `discproof`, `discproof-probe` and
`discproof-drivecheck`.

## Install

Download a package from the [latest release](https://github.com/DiscProof/discproof/releases/latest).

### Fedora: RPM

There's one RPM for each Fedora release: pick the one ending in `.fc45` on Fedora 45, or `.fc44` on Fedora 44.

```bash
sudo dnf install ./discproof-*.fc45.noarch.rpm      # Fedora 44: *.fc44.noarch.rpm
```

### Debian 13 and Ubuntu 25.04 or later: .deb

```bash
sudo apt install ./discproof_*_all.deb
```

The package uses the distribution's PySide6, which Debian has from 13 (trixie) and Ubuntu from 25.04. On Ubuntu 24.04, use the Flatpak.

### Any distribution: Flatpak

```bash
flatpak install --user discproof-*.flatpak
flatpak run com.ericstager.DiscProof
```

The bundle fetches the KDE runtime from Flathub on install. It has access to all devices (Flatpak has no narrower permission for optical drives), the network and your home folder. One thing is missing compared with the RPM and .deb: Plasma's "audio CD inserted" action, which a Flatpak can't install.

All three install the app with its menu entry and icon. To read the drive you must be allowed to open `/dev/sr0`: desktop sessions grant this to the logged-in user, otherwise add yourself to the `cdrom` group (`optical` on some distributions).

### Building the packages

Each script builds from the current git commit (the Flatpak from the working tree) into `dist/`:

| Package | Command | Needs |
|---|---|---|
| RPM | `scripts/build-rpm.sh` | `rpm-build pyproject-rpm-macros python3-devel` |
| .deb | `scripts/build-deb.sh` | `podman`: builds and tests in Debian 13 containers |
| Flatpak | `scripts/build-flatpak.sh [--install]` | `flatpak`: installs the KDE SDK and builder per user |

The first RPM builds usually stop with "Missing build dependencies": the dependencies are worked out from `pyproject.toml` during the build, first the build tools, then (because the build runs the tests) the app's own dependencies. Each time, run the `sudo dnf builddep …` command it prints, then `scripts/build-rpm.sh` again; expect this twice on a fresh system.

After changing Python dependencies, regenerate the Flatpak's pinned wheels with `python3 packaging/flatpak/gen_python_deps.py`.

To build a whole release on your own computer, run `scripts/build-release.sh`, or `scripts/build-release.sh v0.1.0` for a tag. It needs only `podman` and `flatpak`. It builds an RPM for each supported Fedora release, the .deb and the Flatpak at the same time, and puts them in `dist/release-<version>/` with the release notes and SHA-256 checksums.

Releases are built by GitHub Actions (`.github/workflows/release.yml`):

1. Set the version in `pyproject.toml`.
2. Add a `<release>` entry with the notes to `src/discproof/ui/desktop/com.ericstager.DiscProof.metainfo.xml`. Software centres show these notes, and the workflow publishes the same text on GitHub (`packaging/release_notes.py`).
3. Push a matching tag, such as `v0.1.0`. The workflow attaches all three packages to a new GitHub release.

### Per user, with pipx or uv

```bash
sudo dnf install python3-pyside6 flac
pipx install --system-site-packages /path/to/discproof
discproof --install-desktop      # add it to the application menu
```

`--system-site-packages` lets it use Fedora's PySide6. With `uv` (which can't see system packages), install the Qt wheel instead: `uv tool install "/path/to/discproof[qt-wheel]"`. The UI draws its own theme, so it looks the same either way. `discproof --uninstall-desktop` removes the menu entry again.

## First run

1. Insert an audio CD. The app reads it, looks it up on MusicBrainz (then Discogs, then CD-Text) and fetches the cover. If several releases match, it asks you to pick one: compare the barcode or catalog number with your case.
2. A new drive shows an amber **"hasn't been set up yet"** banner. Until you set it up, the app uses the drive's read offset from the AccurateRip drive list (if the drive is listed) and assumes the drive caches audio. That is safe, but slower.
3. Click **Set up drive**. In a minute or two it tests:
   - whether the drive caches audio, and how to empty its cache;
   - whether it has accurate stream;
   - whether its C2 error pointers can be trusted;
   - its read offset.

   A CD that is in AccurateRip lets it confirm the offset. The offset is adopted for good once two different discs agree. C2 is only trusted after a test with a scratched disc.
4. Press **Rip**. The split button chooses the mode:
   - **Secure** (default): every sector is read until two reads agree;
   - **Paranoid**: Secure plus a full test pass, and both CRCs must match;
   - **Burst**: one fast pass, relying on AccurateRip to confirm the result.

   Before reading audio, the app detects each track's pre-gap for the CUE sheet and the log. This can be turned off in Settings.

Try everything without a CD: `discproof --demo` runs the real UI against a simulated disc, offline.

## Output and Plex

Each album goes to `<Library>/<Album artist>/<Album> (<Year>)/` (configurable in Settings):

```
Uncle Tupelo/Anodyne (1993)/
    01 - Slate.flac …           tagged FLAC (MusicBrainz IDs, ISRC, ReplayGain, embedded cover)
    cover.jpg                   front cover, up to 1500 px
    Anodyne.cue                 CUE sheet; pre-gaps are appended to the previous track
    Anodyne.log                 EAC-style rip log with a SHA-256 checksum line
```

Multi-disc sets get a folder per disc (`Disc 1/`, `Disc 2/`), with `cover.jpg` also in the album folder. Plex reads the Vorbis comments (album artist, disc/track numbers, MusicBrainz IDs) and `cover.jpg`. Point a Plex *Music* library at the library folder and keep "Prefer local metadata" on.

## Drive permissions

The app talks to the drive directly with SCSI commands, through the kernel's SG_IO interface on `/dev/sr*`.
On a Plasma desktop, logind already gives the logged-in user read/write access.
Over SSH or on a headless system, add the user to the `cdrom` group: `sudo usermod -aG cdrom $USER`, then log in again.
If only read access is available, ripping still works, but drive speed control is disabled.

## Tools

```bash
discproof-probe /dev/sr0 --read-test   # drive capabilities, TOC, CD-Text, ISRC/MCN, test read
discproof-drivecheck --save            # drive setup from the command line
```

## Development (Fedora)

The app runs on the **system Qt** (Fedora's PySide6), so the virtualenv must see system site-packages.
The UI uses its own dark theme (shared with the portfolio-tracker project, see [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md)).

```bash
sudo dnf install python3-pyside6 python3-pillow flac uv
uv venv --system-site-packages .venv
uv pip install -e . --group dev        # or: .venv/bin/pip install -e . --group dev
.venv/bin/discproof           # or: --demo
scripts/ci.sh                          # ruff, mypy (strict on core), pytest
```

See [docs/TESTING.md](docs/TESTING.md) for the hardware checklist.

## Licence

GPL-3.0-or-later (see `LICENSE`). Bundled fonts: Inter and JetBrains Mono (SIL OFL 1.1). Bundled icons: Lucide (ISC).
