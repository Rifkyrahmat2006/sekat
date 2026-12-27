"""Uji kebocoran di peramban asli. Jalankan: xvfb-run -a dbus-run-session python3 tests/test_leak.py chrome|brave"""
import http.server
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

TMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ |= {"XDG_CONFIG_HOME": TMP.name + "/c", "XDG_DATA_HOME": TMP.name + "/d",
               "XDG_RUNTIME_DIR": TMP.name + "/r",
               "APPDATA": TMP.name + "/c", "LOCALAPPDATA": TMP.name + "/d", "XDG_SESSION_TYPE": "x11"}
os.environ.pop("WAYLAND_DISPLAY", None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sekat import core  # noqa: E402

# Layar uji tidak punya brankas GNOME; tanpa ini peramban menunggu dialognya.
make_command = core.browser_command
core.browser_command = lambda *a: [*(c := make_command(*a))[:-1], "--password-store=basic", c[-1]]

hits = []
udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp.bind(("0.0.0.0", 0))
udp.setblocking(False)
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
    s.connect(("192.0.2.1", 9))
    LAN = s.getsockname()[0]
HTML = """<script>
const pc=new RTCPeerConnection({iceServers:[{urls:'stun:%s:%d'}]});pc.createDataChannel('x');
pc.onicecandidate=e=>{if(e.candidate)fetch('/cand')};
pc.createOffer().then(o=>pc.setLocalDescription(o)).then(()=>fetch('/webrtc-jalan'));
setInterval(()=>fetch('/beat'),500)</script>""" % (LAN, udp.getsockname()[1])


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        hits.append((self.headers["Host"], self.path))
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(HTML.encode() if self.path == "/" else b"ip=1.2.3.4\nloc=ID\n")

    def log_message(self, *a):
        pass


def packets():
    n = 0
    while True:
        try:
            udp.recv(2048)
            n += 1
        except BlockingIOError:
            return n


def wait(check, limit=20):
    end = time.monotonic() + limit
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.2)
    return False


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
threading.Thread(target=web.serve_forever, daemon=True).start()
# Server proxy ini mengarahkan nama apa pun ke halaman uji. Nama 'rahasia.test' tidak ada
# di DNS, jadi hanya bisa terbuka kalau peramban menyerahkan pencarian nama ke proxy.
port = core.free_port()
server = subprocess.Popen([core.xray_path(), "run", "-c", "stdin:"], stdin=subprocess.PIPE,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
server.stdin.write(json.dumps({
    "inbounds": [{"listen": "127.0.0.1", "port": port, "protocol": "socks", "settings": {}}],
    "outbounds": [{"protocol": "freedom", "settings": {
        "redirect": f"127.0.0.1:{web.server_port}", "finalRules": [{"action": "allow"}]}}],
}).encode())
server.stdin.close()
time.sleep(1)
core.CHECK_URL = "http://rahasia.test/cek"
failed = False


def report(label, ok):
    global failed
    failed |= not ok
    print("LOLOS" if ok else "GAGAL", label)


browser = sys.argv[1]
try:
    # Pembanding: tanpa perantara, paket WebRTC memang harus terlihat.
    direct = core.Session(core.Profile(name="langsung", browser=browser,
                                       url=f"http://127.0.0.1:{web.server_port}/"))
    direct.start(); direct.open_browser()
    seen = [0]
    def count():
        seen[0] += packets()
        return seen[0]
    report("pembanding: WebRTC terlihat tanpa perantara", wait(count))
    direct.stop(); time.sleep(1); packets(); hits.clear()

    s = core.Session(core.Profile(name="proxy", kind="socks", host="127.0.0.1", port=port,
                                  browser=browser, url="http://rahasia.test/"))
    s.start(); s.verify(); s.open_browser()
    report("halaman dan pencarian nama lewat proxy", wait(lambda: ("rahasia.test", "/webrtc-jalan") in hits))
    time.sleep(6)
    report("WebRTC tidak bocor", packets() == 0)
    if os.environ.get("SHOT"):
        subprocess.run(["import", "-window", "root", os.environ["SHOT"]])
    report("folder terkunci terdeteksi", core.profile_in_use(s.profile.dir))
    s.tunnel.proc.kill(); s.tunnel.proc.wait(); time.sleep(1); hits.clear(); time.sleep(3)
    report("jalur putus: tidak ada permintaan keluar", not hits and packets() == 0)
    s.tick()
    report("jalur pulih sendiri", wait(lambda: s.tick() and bool(hits)))
    s.stop()
    report("semua proses berhenti", s.browser.poll() is not None and not s.tunnel.alive())
finally:
    core.stop_process(server)
    for name in ("direct", "s"):
        if name in globals():
            globals()[name].stop()
sys.exit(failed)
