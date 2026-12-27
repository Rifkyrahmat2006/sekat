# PyInstaller, dijalankan di MSYS2 UCRT64: pyinstaller packaging/windows/sekat.spec
import os
import sys

root = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
hooks = {"gi": {"icons": ["Adwaita", "hicolor"], "themes": ["Adwaita"], "languages": ["id", "en_GB"],
                "module-versions": {"Gtk": "4.0", "Gdk": "4.0"}}}
app = Analysis(
    [os.path.join(root, "packaging", "windows", "buka_app.py")], pathex=[root], hooksconfig=hooks,
    datas=[(os.path.join(root, "data"), "data"), (os.path.join(root, "licenses"), "licenses"),
           (os.path.join(root, "LICENSE"), "."),
           # Teks lisensi GTK dan pustaka lain yang ikut dibungkus.
           (os.path.join(sys.prefix, "share", "licenses"), "licenses/msys2")],
    # Sebagai data, supaya PyInstaller tidak mengubah isinya.
    binaries=[])
app.datas += [("bin/xray.exe", os.path.join(root, "bin", "xray.exe"), "DATA")]
askpass = Analysis([os.path.join(root, "packaging", "windows", "buka_askpass.py")], pathex=[root])
icon = os.path.join(root, "build", "sekat.ico")
app_exe = EXE(PYZ(app.pure), app.scripts, exclude_binaries=True, name="sekat", console=False,
              icon=icon, upx=False)
# Harus aplikasi konsol: ssh membaca sandi dari keluaran standarnya.
askpass_exe = EXE(PYZ(askpass.pure), askpass.scripts, exclude_binaries=True, name="sekat-askpass",
                  console=True, icon=icon, upx=False)
COLLECT(app_exe, askpass_exe, app.binaries, app.datas, askpass.binaries, askpass.datas,
        name="Sekat", upx=False)
