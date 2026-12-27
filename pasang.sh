#!/bin/sh
# Pasang Sekat ke menu aplikasi pengguna ini. Tidak butuh sudo.
set -e
D=$(cd "$(dirname "$0")" && pwd)
[ -x "$D/bin/xray" ] || "$D/packaging/ambil-xray.sh"
S="${XDG_DATA_HOME:-$HOME/.local/share}"
mkdir -p "$S/applications" "$S/icons/hicolor/scalable/apps"
cp "$D/data/icons/hicolor/scalable/apps/local.sekat.Sekat.svg" "$S/icons/hicolor/scalable/apps/"
cat > "$S/applications/local.sekat.Sekat.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Sekat
Comment=Profil peramban terpisah, masing-masing dengan jalur internet sendiri
Exec="$D/bin/sekat"
Icon=local.sekat.Sekat
Terminal=false
Categories=Network;
EOF
update-desktop-database "$S/applications" 2>/dev/null || true
echo "Sekat terpasang. Cari 'Sekat' di menu aplikasi."
