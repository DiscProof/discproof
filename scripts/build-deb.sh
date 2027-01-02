#!/usr/bin/env bash
# Build the Debian package from the current git commit in a clean Debian 13
# (trixie) container, then install it in a second fresh container and start the
# app there as a check. Needs podman (or docker: CONTAINER=docker).
#   scripts/build-deb.sh            -> dist/deb/discproof_<version>-1_all.deb
#   scripts/build-deb.sh --no-test  -> skip the install check
# The package needs PySide6 from the distribution: Debian 13+ and Ubuntu 25.04+.
# Ubuntu 24.04 has no PySide6; use the Flatpak there.
set -euo pipefail
cd "$(dirname "$0")/.."

engine=${CONTAINER:-podman}
image=${DEB_IMAGE:-docker.io/library/debian:trixie}
version=$(python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')
debver=${version/.dev/\~dev}      # 0.1.0.dev0 -> 0.1.0~dev0 (sorts before 0.1.0)
out="$PWD/dist/deb"
mkdir -p "$out"
rm -f "$out"/discproof_*

if ! git diff --quiet HEAD; then
    echo "warning: uncommitted changes are NOT included (the package is built from HEAD)" >&2
fi
git archive --format=tar.gz --prefix="discproof-$debver/" -o "$out/discproof_$debver.orig.tar.gz" HEAD
commit=$(git rev-parse --short HEAD)

"$engine" run --rm -v "$out:/out:Z" -e DEBVER="$debver" -e COMMIT="$commit" "$image" bash -euo pipefail -c '
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends build-essential devscripts equivs >/dev/null
    cd /tmp && tar xf "/out/discproof_$DEBVER.orig.tar.gz" && cd "discproof-$DEBVER"
    cp -r packaging/debian debian
    cat > debian/changelog <<EOF
discproof ($DEBVER-1) unstable; urgency=medium

  * Built from commit $COMMIT.

 -- The DiscProof authors <bugs@ericstager.com>  $(date -R)
EOF
    mk-build-deps -i -r -t "apt-get -y -qq --no-install-recommends" debian/control >/dev/null
    dpkg-buildpackage -us -uc -b
    cp ../discproof_*.deb /out/
'
rm -f "$out/discproof_$debver.orig.tar.gz"
deb=$(ls "$out"/discproof_*.deb)
echo "Package: $deb"

if [[ "${1:-}" != "--no-test" ]]; then
    echo "==> installing in a fresh container and starting the app"
    "$engine" run --rm -v "$out:/out:Z" "$image" bash -euo pipefail -c '
        export DEBIAN_FRONTEND=noninteractive
        apt-get update -qq
        apt-get install -y -qq --no-install-recommends "/out/$(basename '"$deb"')" >/dev/null
        discproof --version
        QT_QPA_PLATFORM=offscreen discproof --demo --demo-rip --demo-speed 200 \
            --screenshot /out/check.png --screenshot-after 25000
        test -s /out/check.png && echo "app started; screenshot in dist/deb/check.png"
    '
fi
