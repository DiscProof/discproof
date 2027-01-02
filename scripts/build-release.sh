#!/usr/bin/env bash
# Build every package of a release on this computer, without GitHub:
#   scripts/build-release.sh                -> dist/release-<version>/, from the current commit
#   scripts/build-release.sh v0.1.1         -> from a tag or any other commit
#   scripts/build-release.sh --out DIR ...  -> somewhere else
# The folder gets one RPM per Fedora release (FEDORA="44 45"), the .deb, the Flatpak,
# RELEASE-NOTES.md and SHA256SUMS. It appears only when every build has passed.
# Needs podman and flatpak. Each build works on its own fresh clone, so uncommitted
# changes are never included, and they all run at the same time.
set -euo pipefail
cd "$(dirname "$0")/.."

fedoras=${FEDORA:-44 45}
ref=HEAD
out=
while [[ $# -gt 0 ]]; do
    case $1 in
        --out) out=$(realpath -m "${2:?--out needs a folder}"); shift 2 ;;
        -*) sed -n '2,/^set /{/^#/s/^# \?//p}' "$0"; exit 2 ;;
        *) ref=$1; shift ;;
    esac
done
for tool in git podman flatpak python3; do
    command -v "$tool" >/dev/null || { echo "error: $tool is not installed" >&2; exit 1; }
done

commit=$(git rev-parse --verify "$ref^{commit}")
mkdir -p dist
work=$(mktemp -d "$PWD/dist/release-build.XXXXXX")
trap 'trap - INT TERM; echo "stopped; unfinished files are in $work" >&2; kill 0' INT TERM

# No hard links: podman relabels the files it mounts, and must not touch this repo's.
clone() {
    git clone --quiet --no-hardlinks --no-checkout . "$work/$1"
    git -C "$work/$1" checkout --quiet --detach "$commit"
}

clone notes
version=$(python3 -c 'import sys, tomllib; print(tomllib.load(open(sys.argv[1], "rb"))["project"]["version"])' \
    "$work/notes/pyproject.toml")
out=${out:-$PWD/dist/release-$version}
if [[ -e $out ]]; then
    echo "error: $out already exists. Move it away first, or choose another folder with --out." >&2
    rm -rf "$work"
    exit 1
fi
mkdir "$work/release"
if ! python3 "$work/notes/packaging/release_notes.py" "$version" > "$work/release/RELEASE-NOTES.md"; then
    rm -rf "$work"
    exit 1
fi

echo "DiscProof $version, commit ${commit:0:7}"
if [[ $(git rev-parse --quiet --verify "refs/tags/v$version^{commit}") != "$commit" ]]; then
    echo "warning: this commit is not tagged v$version, so this is a test build" >&2
fi
if [[ $ref == HEAD ]] && ! git diff --quiet HEAD; then
    echo "warning: uncommitted changes are NOT included" >&2
fi

build_rpm() {
    podman run --rm --init -v "$work/rpm-fc$1:/src:Z" -w /src "registry.fedoraproject.org/fedora:$1" \
        bash -euo pipefail -c '
            dnf install -y git rpm-build pyproject-rpm-macros python3-devel dnf-plugins-core
            git config --global --add safe.directory /src
            dnf builddep -y packaging/discproof.spec
            # The build asks for its Python dependencies in rounds: 11 means "install these".
            for attempt in 1 2 3 4 5; do
                status=0; scripts/build-rpm.sh || status=$?
                [ "$status" -eq 11 ] || break
                dnf builddep -y dist/rpm/SRPMS/*.buildreqs.nosrc.rpm
            done
            exit "$status"
        '
}
build_deb() { "$work/deb/scripts/build-deb.sh"; }
build_flatpak() { "$work/flatpak/scripts/build-flatpak.sh"; }

names=()
pids=()
start() {
    local name=$1; shift
    clone "$name"
    "$@" > "$work/$name.log" 2>&1 < /dev/null &
    names+=("$name")
    pids+=("$!")
}
for fedora in $fedoras; do start "rpm-fc$fedora" build_rpm "$fedora"; done
start deb build_deb
start flatpak build_flatpak
echo "building: ${names[*]}"
echo "logs: $work/*.log"

failed=0
for i in "${!pids[@]}"; do
    if wait "${pids[$i]}"; then
        echo "ok      ${names[$i]}"
    else
        failed=1
        echo "FAILED  ${names[$i]}; the end of its log:"
        tail -n 20 "$work/${names[$i]}.log" | sed 's/^/    /'
    fi
done
if [[ $failed -ne 0 ]]; then
    echo "error: no release folder written. The full logs are in $work" >&2
    exit 1
fi

for fedora in $fedoras; do cp "$work/rpm-fc$fedora"/dist/rpm/RPMS/noarch/*.fc"$fedora".noarch.rpm "$work/release/"; done
cp "$work"/deb/dist/deb/*.deb "$work"/flatpak/dist/flatpak/*.flatpak "$work/release/"
(cd "$work/release" && sha256sum -- *.rpm *.deb *.flatpak > SHA256SUMS)
mkdir -p "$(dirname "$out")"
mv "$work/release" "$out"
rm -rf "$work"
echo
echo "Release files in $out:"
cat "$out/SHA256SUMS"
