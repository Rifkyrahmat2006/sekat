<div align="center">

<img src="data/icons/hicolor/scalable/apps/local.sekat.Sekat.svg" width="96" alt="Logo Sekat">

# Sekat

**Profil peramban terpisah, masing-masing dengan jalur internet sendiri.**

![Versi](https://img.shields.io/badge/versi-0.2.0-1c3d5a)
![Fedora](https://img.shields.io/badge/Fedora-45-51a2da?logo=fedora&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-11-0078d4)
[![Uji Windows](https://github.com/Rifkyrahmat2006/sekat/actions/workflows/uji.yml/badge.svg)](https://github.com/Rifkyrahmat2006/sekat/actions/workflows/uji.yml)
![Arsitektur](https://img.shields.io/badge/arsitektur-x86__64-555)
![Lisensi](https://img.shields.io/badge/lisensi-MIT-2ea44f)
![GTK](https://img.shields.io/badge/GTK-4-7bdcb5)

</div>

Sekat membuka Chrome, Brave, atau Chromium dalam profil yang saling terpisah. Tiap profil punya cookie, login, dan rute internet sendiri, sehingga akun kerja dan akun pribadi tidak bercampur. Semuanya berjalan di komputer Anda, tanpa akun atau server tambahan.

| Daftar profil | Pengaturan profil |
|:---:|:---:|
| ![Daftar profil Sekat](docs/gambar/daftar.png) | ![Jendela ubah profil](docs/gambar/ubah-profil.png) |

## Fitur

- **Lima pilihan jalur:** langsung, SSH, VLESS, SOCKS5, dan HTTP.
- **Tidak pindah diam-diam:** saat jalur putus, internet profil itu berhenti lalu disambung ulang otomatis.
- **Perlindungan kebocoran:** pencarian nama situs ikut lewat jalur, dan WebRTC tidak boleh keluar di luar jalur.
- **Penyimpanan sandi aman:** sandi dan tautan VLESS berada di brankas GNOME (Linux) atau dienkripsi Windows (DPAPI), bukan di file pengaturan.
- **Tes sambungan:** lihat IP dan negara yang terbaca internet sebelum profil dibuka.

## Pemasangan

### Fedora 45 (RPM)

Unduh `sekat-0.2.0-1.fc45.x86_64.rpm` dari halaman [Releases](../../releases), lalu:

```bash
sudo dnf install ./sekat-0.2.0-1.fc45.x86_64.rpm
```

Paket ini belum ditandatangani. Cocokkan sidik jarinya dengan `SHA256SUMS` di halaman yang sama:

```bash
sha256sum -c --ignore-missing SHA256SUMS
```

Untuk mencopot: `sudo dnf remove sekat`. Data profil Anda tidak ikut terhapus.

### Windows 11 (x64)

> Pemasang Windows sudah lolos uji otomatis, tetapi **belum dirilis**. Berkasnya akan muncul di Releases setelah diuji di PC Windows 11.

1. Unduh `sekat-0.2.0-windows-x64-setup.exe` dari halaman [Releases](../../releases).
2. Jalankan. Tidak perlu hak administrator.

Pemasang belum ditandatangani, jadi Windows bisa menampilkan peringatan SmartScreen. Cocokkan dulu sidik jarinya dengan `SHA256SUMS` lewat PowerShell:

```powershell
Get-FileHash .\sekat-0.2.0-windows-x64-setup.exe
```

Untuk mencopot: **Settings > Apps > Installed apps > Sekat**. Data profil Anda tidak ikut terhapus.

> Versi Windows diuji otomatis di Windows Server 2025, belum di berbagai PC Windows 11.

### Dari kode sumber (Linux)

Butuh Python 3.11+, PyGObject, GTK 4, libadwaita 1.6+, libsecret, OpenSSH, curl, dan salah satu peramban di atas.

```bash
./packaging/ambil-xray.sh   # unduh Xray resmi dan cocokkan sidik jarinya
./bin/sekat                 # jalankan langsung
./pasang.sh                 # atau tambahkan ke menu aplikasi
```

Jika nanti beralih ke RPM, hapus dulu pintasan dari `pasang.sh`, karena pintasan itu didahulukan oleh GNOME:

```bash
rm ~/.local/share/applications/local.sekat.Sekat.desktop
```

## Cara pakai

1. Klik **Buat profil**, lalu isi nama dan halaman awal.
2. Pilih jalur di bagian **Lewat** dan isi datanya.
3. Buka menu titik tiga, pilih **Tes sambungan**.
4. Klik **Buka**.

| Jalur | Yang diisi |
|---|---|
| SSH | Nama dari `~/.ssh/config`, atau alamat, pengguna, dan kunci |
| VLESS | Tautan `vless://` lengkap |
| SOCKS5, HTTP | Alamat dan port, atau tempel `host:port:pengguna:sandi` |

## Cara kerja

```mermaid
flowchart LR
    A[Profil A] --> B1[Peramban A] --> T1[SSH] --> S1[Server 1] --> I((Internet))
    C[Profil B] --> B2[Peramban B] --> T2[Xray] --> S2[Server 2] --> I
```

Setiap jalur membuka pintu lokal di `127.0.0.1` yang dipakai oleh satu profil. Peramban tidak diberi rute cadangan.

| Data | Linux | Windows |
|---|---|---|
| Daftar profil, tanpa sandi | `~/.config/sekat/profiles.json` | `%APPDATA%\Sekat\profiles.json` |
| Cookie dan login peramban | `~/.local/share/sekat/profiles/` | `%LOCALAPPDATA%\Sekat\profiles\` |
| Sandi dan tautan VLESS | Brankas kata sandi GNOME | `%LOCALAPPDATA%\Sekat\secrets\`, terenkripsi |

## Batasan

- Sekat memisahkan login dan IP, tetapi **tidak menyamarkan ciri perangkat**. Situs masih bisa menebak bahwa beberapa profil berasal dari komputer yang sama.
- Pintu lokal tidak memakai sandi, jadi program lain di komputer yang sama dapat memakainya selama profil terbuka.
- Server SSH baru dipercaya saat pertama tersambung. Perubahan identitas sesudahnya ditolak.
- Saat memeriksa jalur, Sekat menghubungi `cloudflare.com/cdn-cgi/trace`.
- Pengguna bertanggung jawab mematuhi ketentuan situs dan penyedia jaringan yang dipakai.

## Pengembangan

```bash
python3 tests/test_core.py                                              # sambungan
xvfb-run -a dbus-run-session python3 tests/test_leak.py chrome          # kebocoran
./packaging/build-rpm.sh 45                                             # RPM, butuh Podman
```

| Folder | Isi |
|---|---|
| `sekat/core.py` | Profil, jalur, dan peluncuran peramban |
| `sekat/app.py` | Tampilan GTK |
| `sekat/secrets.py` | Penyimpanan sandi |
| `sekat/platform/` | Bagian khusus Linux dan Windows |
| `packaging/` | Pembuatan RPM, pemasang Windows, dan versi Xray |

Pemasang Windows dibangun dan diuji oleh GitHub Actions di setiap perubahan. RPM selalu dibangun dari commit terakhir di kontainer Fedora yang bersih. Nomor versi diatur di `sekat/__init__.py`.

## Rencana

Berikutnya: uji di PC Windows 11 dan penandatanganan paket. Rincian versi Windows ada di [dokumen rencana](docs/RENCANA-WINDOWS.md). Riwayat rilis ada di [CHANGELOG.md](CHANGELOG.md).

## Lisensi

Sekat memakai lisensi [MIT](LICENSE). Paket menyertakan [Xray-core](https://github.com/XTLS/Xray-core) tanpa perubahan di bawah [MPL 2.0](licenses/Xray-MPL-2.0.txt). Pemasang Windows juga menyertakan GTK dan pustaka lain dari [MSYS2](https://packages.msys2.org); teks lisensinya ada di folder `_internal\licenses\msys2`.
