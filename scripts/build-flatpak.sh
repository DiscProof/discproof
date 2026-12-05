#!/usr/bin/env bash
# Build the Flatpak from the working tree and write a single-file bundle:
#   scripts/build-flatpak.sh            -> dist/flatpak/discproof-<version>.flatpak
#   scripts/build-flatpak.sh --install  -> also install it for your user
# The first run installs the KDE runtime, the PySide base and the builder (a few GB,
# per user, from Flathub). Install a bundle elsewhere with:
#   flatpak install --user discproof-<version>.flatpak
set -euo pipefail
cd "$(dirname "$0")/.."

app=io.github.discproof.DiscProof
manifest=packaging/flatpak/$app.yml
version=$(python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')
out=dist/flatpak
mkdir -p "$out"

flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user --noninteractive --or-update flathub \
    org.kde.Platform//6.11 org.kde.Sdk//6.11 io.qt.PySide.BaseApp//6.11 org.flatpak.Builder

builder=(flatpak run --filesystem="$PWD" org.flatpak.Builder)
"${builder[@]}" --user --force-clean --disable-rofiles-fuse \
    --state-dir="$out/.flatpak-builder" --repo="$out/repo" \
    "$out/build-dir" "$manifest"
bundle="$out/discproof-$version.flatpak"
flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo \
    "$out/repo" "$bundle" "$app"
echo "Bundle: $bundle"

if [[ "${1:-}" == "--install" ]]; then
    flatpak install --user --noninteractive --reinstall "$bundle"
    echo "Run it with: flatpak run $app"
fi
