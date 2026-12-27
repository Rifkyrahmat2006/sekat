#!/bin/sh
# Bangun RPM di kontainer Fedora bersih. Hasilnya di dist/. Contoh: packaging/build-rpm.sh 45
set -eu
D=$(cd "$(dirname "$0")/.." && pwd)
FEDORA=${1:-45}
. "$D/packaging/xray.env"
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$D/sekat/__init__.py")
"$D/packaging/ambil-xray.sh"
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
mkdir -p "$D/dist"
# Hanya isi commit terakhir yang dikemas.
git -C "$D" archive --prefix="sekat-$VERSION/" -o "$W/sekat-$VERSION.tar.gz" HEAD
cp "$D/.cache/Xray-linux-64-$XRAY_VERSION.zip" "$D/packaging/sekat.spec" "$W/"
# Alat pembuat RPM disimpan sebagai image, jadi hanya diunduh sekali.
IMAGE="localhost/sekat-builder:$FEDORA"
podman build -q -t "$IMAGE" - <<EOF
FROM registry.fedoraproject.org/fedora:$FEDORA
RUN dnf -qy --setopt=install_weak_deps=False install rpm-build desktop-file-utils python3 unzip
EOF
podman run --rm --network=none -v "$W:/w:Z" "$IMAGE" \
  rpmbuild -bb /w/sekat.spec --define '_sourcedir /w' --define '_rpmdir /w/out' \
  --define "app_version $VERSION" --define "xray_version $XRAY_VERSION"
cp "$W"/out/x86_64/*.rpm "$D/dist/"
cd "$D/dist" && sha256sum -- *.rpm > SHA256SUMS && cat SHA256SUMS
