"""Kalau Sekat dimatikan paksa, jalur dan peramban tidak boleh tertinggal.
Jalankan: python3 tests/test_kill.py chrome   (Linux: lewat xvfb-run -a dbus-run-session)"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHILD = """
import json, sys, time
sys.path.insert(0, sys.argv[1])
from sekat import core
p = core.Profile(name="uji", kind="socks", host="127.0.0.1", port=9, browser=sys.argv[2], url="about:blank")
s = core.Session(p)
s.start(); s.tunnel.wait_ready(); s.open_browser(); time.sleep(6)
print(json.dumps([s.tunnel.proc.pid, s.browser.pid, core.profile_in_use(p.dir), str(p.dir)]), flush=True)
time.sleep(60)
"""


def running(pid):
    if sys.platform == "win32":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in out.stdout
    try:
        return Path(f"/proc/{pid}/stat").read_text().split(") ")[1][0] != "Z"
    except OSError:
        return False


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    env = os.environ | {k: tmp for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR",
                                         "APPDATA", "LOCALAPPDATA")}
    env.pop("WAYLAND_DISPLAY", None)
    sekat = subprocess.Popen([sys.executable, "-B", "-c", CHILD, str(ROOT), sys.argv[1]],
                             stdout=subprocess.PIPE, text=True, env=env)
    tunnel, browser, in_use, folder = json.loads(sekat.stdout.readline())
    assert running(tunnel) and running(browser), "jalur atau peramban tidak sempat hidup"
    assert in_use, "folder profil yang terpakai tidak terdeteksi"
    sekat.kill()
    sekat.wait()
    end = time.monotonic() + 15
    while (running(tunnel) or running(browser)) and time.monotonic() < end:
        time.sleep(0.3)
    left = [name for name, pid in (("jalur", tunnel), ("peramban", browser)) if running(pid)]
    print("GAGAL, tertinggal: " + ", ".join(left) if left else "LOLOS tidak ada proses tertinggal")
    sys.exit(bool(left))
