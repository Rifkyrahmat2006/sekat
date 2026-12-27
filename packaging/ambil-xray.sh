#!/bin/sh
# Unduh Xray resmi, cocokkan sidik jarinya, lalu taruh di bin/.
# Tanpa argumen: Linux. Dengan "windows": bin/xray.exe.
set -eu
D=$(cd "$(dirname "$0")/.." && pwd)
. "$D/packaging/xray.env"
NAME=Xray-linux-64 EXE=xray
[ "${1:-}" != windows ] || { NAME=Xray-windows-64 EXE=xray.exe XRAY_SHA256=$XRAY_WINDOWS_SHA256; }
ZIP="$D/.cache/$NAME-$XRAY_VERSION.zip"
mkdir -p "$D/.cache"
[ -f "$ZIP" ] || {
  curl -fL --retry 3 -o "$ZIP.part" \
    "https://github.com/XTLS/Xray-core/releases/download/v$XRAY_VERSION/$NAME.zip"
  mv "$ZIP.part" "$ZIP"
}
echo "$XRAY_SHA256  $ZIP" | sha256sum -c --quiet
# Tulis ke file baru lalu ganti, supaya aman walau Xray sedang dipakai.
python3 -I - "$ZIP" "$D/bin/$EXE" <<'PY'
import os, sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z, open(sys.argv[2] + ".new", "wb") as f:
    f.write(z.read(os.path.basename(sys.argv[2])))
os.chmod(sys.argv[2] + ".new", 0o755)
os.replace(sys.argv[2] + ".new", sys.argv[2])
PY
echo "Xray $XRAY_VERSION siap di bin/$EXE"
