# Dibangun lewat packaging/build-rpm.sh, yang mengisi app_version dan xray_version.
%global debug_package %{nil}
# Biner Xray harus tetap sama persis dengan rilis resminya.
%global __strip /usr/bin/true
%global _build_id_links none
# Padatkan dengan semua inti prosesor.
%global _binary_payload w19T0.zstdio

Name:           sekat
Version:        %{app_version}
Release:        1%{?dist}
Summary:        Browser profiles with separate network routes
Summary(id):    Profil peramban terpisah dengan jalur internet sendiri

License:        MIT AND MPL-2.0
Source0:        sekat-%{version}.tar.gz
Source1:        Xray-linux-64-%{xray_version}.zip
ExclusiveArch:  x86_64

BuildRequires:  desktop-file-utils
BuildRequires:  python3
BuildRequires:  unzip

Requires:       curl
Requires:       gobject-introspection
Requires:       gtk4
Requires:       hicolor-icon-theme
Requires:       libadwaita >= 1.6
Requires:       libsecret
Requires:       openssh-clients
Requires:       python3 >= 3.11
Requires:       python3-gobject
Requires:       util-linux
Provides:       bundled(xray-core) = %{xray_version}

%description
Sekat manages Chrome, Brave or Chromium profiles on GNOME. Every profile keeps
its own cookies and logins, and uses its own route: direct, SSH, VLESS, SOCKS5
or HTTP. If a route drops, the profile goes offline instead of falling back to
the normal connection.

%prep
%autosetup
unzip -q -o %{SOURCE1} xray -d bin

%build

%install
app=%{buildroot}%{_prefix}/lib/sekat
install -d $app/bin $app/sekat/platform %{buildroot}%{_bindir}
install -pm 0644 sekat/*.py $app/sekat/
install -pm 0644 sekat/platform/*.py $app/sekat/platform/
install -pm 0755 bin/sekat bin/sekat-askpass bin/xray $app/bin/
ln -s ../lib/sekat/bin/sekat %{buildroot}%{_bindir}/sekat
install -Dpm 0644 data/icons/hicolor/scalable/apps/local.sekat.Sekat.svg \
    %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/local.sekat.Sekat.svg
desktop-file-install --dir=%{buildroot}%{_datadir}/applications packaging/local.sekat.Sekat.desktop

%check
python3 -B tests/test_core.py Parsing
cmp bin/xray %{buildroot}%{_prefix}/lib/sekat/bin/xray

%files
%license LICENSE licenses/*
%doc README.md CHANGELOG.md
%{_bindir}/sekat
%{_prefix}/lib/sekat/
%{_datadir}/applications/local.sekat.Sekat.desktop
%{_datadir}/icons/hicolor/scalable/apps/local.sekat.Sekat.svg

%changelog
* Mon Dec 28 2026 Rifkyrahmat2006 - 0.2.0-1
- Kode sistem dipisah agar Windows didukung

* Mon Dec 28 2026 Rifkyrahmat2006 - 0.1.1-1
- Lisensi menjadi MIT

* Mon Dec 28 2026 Rifkyrahmat2006 - 0.1.0-1
- Rilis pertama
