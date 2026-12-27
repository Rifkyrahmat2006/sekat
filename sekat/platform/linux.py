import os
import shutil
import subprocess
from pathlib import Path

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "sekat"
DATA = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share") / "sekat"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or DATA / "run") / "sekat"
XRAY = "xray"
ASKPASS = "sekat-askpass"
CURL_OPTIONS = []
VAULT = "brankas kata sandi GNOME"
BROWSERS = {
    "chrome": ("Google Chrome", ["/opt/google/chrome/chrome", "google-chrome-stable"]),
    "brave": ("Brave", ["/opt/brave.com/brave/brave", "brave-browser"]),
    "chromium": ("Chromium", ["chromium", "chromium-browser"]),
}


def find_browser(key):
    for path in BROWSERS[key][1]:
        real = shutil.which(path)
        if real:
            return real
    return None


def spawn(cmd, **options):
    """Jalankan proses yang ikut mati bersama Sekat. Harus dari thread utama."""
    setpriv = shutil.which("setpriv")
    if setpriv:
        cmd = [setpriv, "--pdeathsig", "TERM", *cmd]
    return subprocess.Popen(cmd, start_new_session=True, **options)


def ask_browser_to_close(proc):
    proc.terminate()


def profile_in_use(folder):
    """Apakah ada peramban yang masih memakai folder profil ini?"""
    try:
        pid = int(os.readlink(folder / "SingletonLock").rsplit("-", 1)[1])
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
    except (OSError, ValueError, IndexError):
        return False
    return str(folder).encode() in cmdline
