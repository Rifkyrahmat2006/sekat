#!/bin/sh
# Unduh Xray resmi, cocokkan sidik jarinya, lalu taruh di bin/xray.
set -eu
D=$(cd "$(dirname "$0")/.." && pwd)
. "$D/packaging/xray.env"
ZIP="$D/.cache/Xray-linux-64-$XRAY_VERSION.zip"
mkdir -p "$D/.cache"
[ -f "$ZIP" ] || {
  curl -fL --retry 3 -o "$ZIP.part" \
    "https://github.com/XTLS/Xray-core/releases/download/v$XRAY_VERSION/Xray-linux-64.zip"
  mv "$ZIP.part" "$ZIP"
}
echo "$XRAY_SHA256  $ZIP" | sha256sum -c --quiet
# Tulis ke file baru lalu ganti, supaya aman walau Xray sedang dipakai.
python3 -I - "$ZIP" "$D/bin/xray" <<'PY'
import os, sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z, open(sys.argv[2] + ".new", "wb") as f:
    f.write(z.read("xray"))
os.chmod(sys.argv[2] + ".new", 0o755)
os.replace(sys.argv[2] + ".new", sys.argv[2])
PY
echo "Xray $XRAY_VERSION siap di bin/xray"
