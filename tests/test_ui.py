"""Uji tampilan asli. Set SHOT ke sebuah folder untuk menyimpan gambar layar."""
import os
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

TMP = tempfile.mkdtemp(prefix="sekat-ui-")
os.environ |= {k: TMP for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR",
                                "APPDATA", "LOCALAPPDATA")}
if sys.platform != "win32":
    os.environ |= {"GDK_BACKEND": "x11", "GSK_RENDERER": "cairo"}
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sekat import app, core, secrets  # noqa: E402
from gi.repository import GLib  # noqa: E402

vault = {}
secrets.get = lambda i: vault.get(i, "")
secrets.put = lambda i, name, value: vault.__setitem__(i, value)
# Uji tampilan tidak bergantung pada peramban atau internet mesin ini.
core.installed_browsers = lambda: {"chrome": ("Google Chrome", "x"), "brave": ("Brave", "y")}
core.check_internet = lambda *a: ("203.0.113.7", "ID")
result = 1


def shot(name):
    folder = os.environ.get("SHOT")
    if not folder:
        return
    path = os.path.join(folder, f"ui-{name}.png")
    if sys.platform == "win32":
        subprocess.run(["powershell", "-NoProfile", "-File",
                        str(Path(__file__).with_name("layar.ps1")), path])
    else:
        subprocess.run(["import", "-window", "root", path])


def steps(application):
    global result
    window = application.get_active_window()
    yield 1500
    shot("kosong")
    window.edit()
    yield 900
    editor = window.get_visible_dialog()
    editor.name.set_text("Kerja <A&B>")
    editor.kind.set_selected(core.KINDS.index("socks"))
    editor.host.set_text("10.0.0.5:1080:budi:rahasia")
    yield 500
    shot("editor")
    editor.on_save()
    yield 900
    p = window.store.profiles[0]
    assert (p.host, p.port, p.user, vault[p.id]) == ("10.0.0.5", 1080, "budi", "rahasia"), p
    window.duplicate(p)
    copy = window.store.profiles[1]
    assert vault[copy.id] == "rahasia" and copy.id != p.id
    window.store.put(core.Profile(name="Pribadi"))
    window.store.put(core.Profile(name="Rusak", kind="vless"))
    window.rebuild()
    yield 500
    shot("daftar")
    window.toggle(window.store.profiles[3])
    yield 1500
    assert not window.sessions
    dialog = window.get_visible_dialog()
    assert "VLESS" in dialog.get_body(), dialog.get_body()
    dialog.force_close()
    window.test(window.store.profiles[2])
    yield 1500
    assert not window.testing
    shot("tes")
    result = 0


def main():
    application = app.App()
    running = None

    def advance():
        nonlocal running
        running = running or steps(application)
        try:
            GLib.timeout_add(next(running), advance)
        except StopIteration:
            application.quit()
        except Exception:
            traceback.print_exc()
            application.quit()
        return False
    GLib.timeout_add(800, advance)
    application.run([])
    print("GAGAL tampilan" if result else "LOLOS tampilan")
    return result


sys.exit(main())
