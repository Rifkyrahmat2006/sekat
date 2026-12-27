# Scope: Sekat untuk Windows

Versi 2 — 2026-12-28 — Status: **Disetujui 2026-12-28** (versi 1), perubahan teknis di bawah

**Perubahan dari versi 1:**
- Sandi memakai enkripsi DPAPI langsung, bukan Credential Manager. Alasan: tautan VLESS REALITY dengan kunci pascakuantum bisa melebihi batas ukuran Credential Manager.
- Mesin uji adalah Windows Server 2025 di GitHub Actions. Alasan: RAM laptop tidak cukup untuk mesin virtual. Uji di Windows 11 sungguhan tetap diperlukan untuk syarat selesai 1.
- Seluruh Sekat dimasukkan ke satu Job Object, bukan tiap proses satu per satu. Alasan: tidak ada celah saat peramban baru dibuka.

**Kemajuan 2026-12-28:** tahap 1 sampai 4 lolos di Windows Server 2025. Syarat selesai 2 dan 3 terpenuhi. Syarat 1 menunggu uji di Windows 11. Syarat 4 baru diuji untuk penyimpanan sandi, belum dengan pencarian di seluruh folder. Tahap 5 menunggu keputusan di bawah.

**Masalah:** Sekat 0.1.0 hanya tersedia untuk Fedora, sehingga pengguna Windows tidak bisa memakainya. Tampilan, brankas sandi, dan pengelolaan prosesnya memakai komponen Linux (sumber: kode di `sekat/`).

**Termasuk:**
- Pemasang `.exe` untuk Windows 11 x64 yang membuat pintasan di menu Start dan bisa dicopot.
- Fungsi profil yang sama: buat, ubah, duplikat, hapus, tes, buka, tutup.
- Lima jalur yang sama: langsung, SSH, VLESS, SOCKS5, HTTP.
- Sandi tersimpan di Windows, tidak pernah berupa teks biasa di file.
- Jalur putus membuat profil berhenti, sama seperti di Linux.
- Satu basis kode untuk Linux dan Windows.

**Tidak termasuk:**
- Windows 10, Windows ARM, dan macOS (alasan: menambah beban uji sebelum versi pertama terbukti).
- Microsoft Store dan pembaruan otomatis (alasan: menyusul setelah pemasang stabil).
- Memindahkan profil atau login dari Linux (alasan: cookie terikat ke brankas tiap sistem).
- Penyamaran ciri perangkat (alasan: di luar tujuan Sekat).

**Selesai jika:**
1. Di Windows 11 yang baru dipasang, tanpa Python atau MSYS2, Sekat terpasang, terbuka, dan tercopot dari Settings.
2. Semua uji di `tests/test_core.py` dan `tests/test_leak.py` lolos di Windows untuk Chrome dan Brave.
3. Setelah `sekat.exe` dimatikan paksa lewat Task Manager, tidak ada `xray.exe`, `ssh.exe`, atau peramban milik Sekat yang tersisa.
4. Pencarian sandi uji di `%APPDATA%\Sekat` dan `%LOCALAPPDATA%\Sekat` tidak menemukan apa pun.

**Hasil pertama:** jendela Sekat yang ada sekarang, dibungkus menjadi folder `.exe` dan terbuka di Windows bersih. Tanggal: disepakati nanti. Membuktikan: tampilan GTK bisa dipakai ulang di Windows.

## Perubahan teknis

| Bagian | Linux sekarang | Usulan Windows |
|---|---|---|
| Tampilan | GTK 4 dan libadwaita | Sama, lewat MSYS2 UCRT64, dibungkus PyInstaller |
| Brankas sandi | libsecret | DPAPI, file terenkripsi di `%LOCALAPPDATA%\Sekat\secrets` |
| Mesin VLESS dan proxy | `xray` | `xray.exe` resmi dengan versi dan sidik jari terkunci |
| SSH | OpenSSH dan `sekat-askpass` | `ssh.exe` bawaan Windows dan `sekat-askpass.exe` |
| Proses ikut mati | `setpriv --pdeathsig` | Job Object, `KILL_ON_JOB_CLOSE` |
| Tutup peramban | sinyal `SIGTERM` | Pesan tutup jendela, lalu paksa bila perlu |
| Profil sedang dipakai | `SingletonLock` | `lockfile` yang dikunci peramban |
| Lokasi peramban | daftar path Linux | Registry `App Paths` dan folder Program Files |
| Folder data | XDG | `%APPDATA%\Sekat` dan `%LOCALAPPDATA%\Sekat` |
| Pemasang | RPM | Inno Setup |

## Urutan kerja

```mermaid
flowchart LR
    T1[1. Bukti tampilan] --> T2[2. Lapisan sistem] --> T3[3. Uji jalur dan kebocoran] --> T4[4. Pemasang] --> T5[5. Rilis]
    T1 -. gagal .-> Q[Ganti tampilan ke PySide6]
    Q --> T2
```

1. **Bukti tampilan.** Lanjut jika hasil pertama di atas tercapai.
2. **Lapisan sistem.** Kode khusus sistem dipindah ke `sekat/platform/linux.py` dan `windows.py`. Lanjut jika uji Linux tetap lolos.
3. **Uji jalur dan kebocoran.** Lanjut jika syarat selesai 2 dan 3 terpenuhi.
4. **Pemasang.** Lanjut jika syarat selesai 1 dan 4 terpenuhi.
5. **Rilis.** Tag versi dan unggah pemasang beserta `SHA256SUMS`.

**Risiko:**
- Bungkusan GTK rusak atau terlalu besar. Tanda: jendela tidak terbuka di Windows bersih. Tindakan: pindah ke PySide6, `core.py` tetap dipakai.
- `ssh.exe` tidak mau mengambil sandi dari Sekat. Tanda: SSH bersandi diam atau meminta terminal. Tindakan: sertakan OpenSSH lain, atau rilis awal dengan kunci saja.
- Windows memperingatkan aplikasi tidak dikenal. Tanda: layar SmartScreen saat memasang. Tindakan: beli sertifikat penanda tangan.
- Peramban melepaskan diri dari proses Sekat. Tanda: status "Tutup" padahal jendela masih terbuka. Tindakan: lacak lewat Job Object, bukan satu PID.

**Keputusan yang diperlukan:**
- Sertifikat: beli atau rilis tanpa tanda tangan. Memutuskan: pemilik proyek. Menahan: tahap 5.
- Uji akhir di PC Windows 11: siapa dan kapan. Memutuskan: pemilik proyek. Menahan: tahap 5.

**Penanggung jawab:** semua bagian belum ditentukan.

**Asumsi, belum diuji di Windows:** pilihan peramban di Windows menerima opsi WebRTC yang sama; paket libadwaita di MSYS2 cukup baru (1.6+); target pertama hanya Windows 11 x64.

**Rujukan:** [PyGObject di Windows](https://pygobject.gnome.org/getting_started.html), [penyebaran aplikasi PyGObject](https://pygobject.gnome.org/guide/deploy.html), [Job Object](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createjobobjecta), [laporan askpass OpenSSH di Windows](https://gitlab.com/tortoisegit/tortoisegit/-/issues/3996).
