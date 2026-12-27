"""Inti Sekat: profil, sambungan (tunnel), dan peluncuran peramban. Tanpa GTK."""
import dataclasses
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from .errors import SekatError
from .platform import (ASKPASS, BROWSERS, CONFIG, CURL_OPTIONS, DATA, RUNTIME, XRAY,
                       ask_browser_to_close, find_browser, profile_in_use, spawn)

# Di paket Windows, berkas pendamping berada di folder yang ditentukan PyInstaller.
ROOT = Path(getattr(sys, "_MEIPASS", None) or Path(__file__).resolve().parent.parent)
ASKPASS_PATH = (Path(sys.executable).parent if getattr(sys, "frozen", False) else ROOT / "bin") / ASKPASS
# Mengembalikan IP dan negara yang dilihat internet; dipakai untuk membuktikan jalur hidup.
CHECK_URL = os.environ.get("SEKAT_CHECK_URL", "https://www.cloudflare.com/cdn-cgi/trace")

KINDS = ["direct", "ssh", "vless", "socks", "http"]
KIND_LABELS = {
    "direct": "Langsung (tanpa perantara)",
    "ssh": "SSH ke server",
    "vless": "VLESS",
    "socks": "Proxy SOCKS5",
    "http": "Proxy HTTP",
}


@dataclasses.dataclass
class Profile:
    name: str = ""
    url: str = "https://muse.ai"
    kind: str = "direct"
    host: str = ""
    port: int = 0
    user: str = ""
    key: str = ""
    browser: str = "chrome"
    id: str = dataclasses.field(default_factory=lambda: uuid.uuid4().hex[:12])

    @property
    def dir(self):
        return DATA / "profiles" / self.id

    def validate(self, secret=""):
        self.name = self.name.strip()
        self.url = self.url.strip()
        self.host = self.host.strip()
        self.user = self.user.strip()
        if not self.name:
            raise SekatError("Isi nama profil dulu.")
        if self.url and "://" not in self.url:
            self.url = "https://" + self.url
        parts = urlsplit(self.url)
        if self.url and (parts.scheme not in ("http", "https") or not parts.hostname):
            raise SekatError("Alamat halaman awal harus berupa situs, misalnya https://muse.ai.")
        if self.kind == "vless":
            parse_vless(secret)
        elif self.kind != "direct":
            if not re.fullmatch(r"[A-Za-z0-9_\[][A-Za-z0-9._:\]\-]*", self.host):
                raise SekatError("Alamat server belum benar.")
            if self.user.startswith("-") or re.search(r"\s", self.user):
                raise SekatError("Nama pengguna tidak boleh berisi spasi atau diawali tanda minus.")
            if not 0 <= self.port <= 65535 or (self.kind != "ssh" and not self.port):
                raise SekatError("Isi port antara 1 sampai 65535.")


class Store:
    def __init__(self, path=None):
        self.path = path or CONFIG / "profiles.json"
        self.profiles = []
        if self.path.exists():
            known = {f.name for f in dataclasses.fields(Profile)}
            for raw in json.loads(self.path.read_text(encoding="utf-8")):
                profile = Profile(**{k: v for k, v in raw.items() if k in known})
                # ID menjadi nama folder, jadi bentuknya harus pasti.
                if re.fullmatch(r"[0-9a-f]{12}", profile.id) and profile.kind in KINDS:
                    self.profiles.append(profile)

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        tmp = self.path.with_suffix(".tmp")
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump([dataclasses.asdict(p) for p in self.profiles], f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    def put(self, profile):
        for i, old in enumerate(self.profiles):
            if old.id == profile.id:
                self.profiles[i] = profile
                break
        else:
            self.profiles.append(profile)
        self.save()

    def remove(self, profile):
        self.profiles = [p for p in self.profiles if p.id != profile.id]
        self.save()


# ---------- pembacaan alamat ----------

def parse_proxy(text):
    """'host:port', 'host:port:user:pass', atau 'socks5://user:pass@host:port'."""
    text = text.strip()
    kind = None
    try:
        if "://" in text:
            u = urlsplit(text)
            kind = {"socks5": "socks", "socks5h": "socks", "socks": "socks", "http": "http"}.get(u.scheme)
            if not kind or not u.hostname or not u.port:
                raise ValueError
            return kind, u.hostname, u.port, unquote(u.username or ""), unquote(u.password or "")
        bits = text.split(":", 3)
        if len(bits) not in (2, 4) or not bits[0]:
            raise ValueError
        user, password = bits[2:] if len(bits) == 4 else ("", "")
        return kind, bits[0], int(bits[1]), user, password
    except ValueError:
        raise SekatError("Format proxy belum benar. Contoh: host:port:pengguna:sandi") from None


def parse_vless(link):
    """Ubah tautan vless:// menjadi outbound Xray."""
    try:
        u = urlsplit((link or "").strip())
        if u.scheme != "vless" or not u.username or not u.hostname or not u.port:
            raise ValueError
        user_id = str(uuid.UUID(unquote(u.username)))
    except ValueError:
        raise SekatError("Tautan VLESS belum benar. Bentuknya: vless://ID@server:port?...") from None
    q = {k: v[0] for k, v in parse_qs(u.query).items()}
    settings = {
        "address": u.hostname, "port": u.port, "id": user_id,
        "encryption": q.get("encryption") or "none",
    }
    if q.get("flow"):
        settings["flow"] = q["flow"]

    net = q.get("type") or "tcp"
    net = {"raw": "tcp", "websocket": "ws", "splithttp": "xhttp"}.get(net, net)
    stream = {"network": net}
    path, host = q.get("path") or "/", q.get("host", "")
    if net == "ws":
        stream["wsSettings"] = {"path": path, "host": host}
    elif net == "httpupgrade":
        stream["httpupgradeSettings"] = {"path": path, "host": host}
    elif net == "xhttp":
        stream["xhttpSettings"] = {"path": path, "host": host, "mode": q.get("mode") or "auto"}
        if q.get("extra"):
            try:
                stream["xhttpSettings"]["extra"] = json.loads(q["extra"])
            except ValueError:
                raise SekatError("Bagian 'extra' pada tautan VLESS rusak.") from None
    elif net == "grpc":
        stream["grpcSettings"] = {
            "serviceName": q.get("serviceName", ""), "authority": q.get("authority", ""),
            "multiMode": q.get("mode") == "multi",
        }
    elif net != "tcp" or q.get("headerType", "none") not in ("", "none"):
        raise SekatError(f"Jenis VLESS '{net}' dengan pengaturan ini belum didukung.")

    security = q.get("security") or "none"
    sni = q.get("sni") or host or u.hostname
    if security == "tls":
        stream["security"] = "tls"
        stream["tlsSettings"] = {"serverName": sni, "fingerprint": q.get("fp") or "chrome"}
        if q.get("alpn"):
            stream["tlsSettings"]["alpn"] = q["alpn"].split(",")
    elif security == "reality":
        if not q.get("pbk"):
            raise SekatError("Tautan REALITY tidak memuat kunci publik (pbk).")
        stream["security"] = "reality"
        stream["realitySettings"] = {
            "serverName": sni, "fingerprint": q.get("fp") or "chrome", "password": q["pbk"],
            "shortId": q.get("sid", ""), "spiderX": q.get("spx", ""),
        }
        if q.get("pqv"):
            stream["realitySettings"]["mldsa65Verify"] = q["pqv"]
    elif security != "none":
        raise SekatError(f"Keamanan VLESS '{security}' belum didukung.")
    return {"protocol": "vless", "settings": settings, "streamSettings": stream}


def xray_config(profile, secret, port):
    if profile.kind == "vless":
        outbound = parse_vless(secret)
    else:
        settings = {"address": profile.host.strip("[]"), "port": profile.port}
        if profile.user:
            settings |= {"user": profile.user, "pass": secret or ""}
        outbound = {"protocol": profile.kind, "settings": settings}
    return {
        "log": {"loglevel": "warning", "access": "none"},
        "inbounds": [{
            "listen": "127.0.0.1", "port": port, "protocol": "socks",
            "settings": {"auth": "noauth", "udp": False},
        }],
        # Satu-satunya jalan keluar. Tidak ada jalur 'langsung' sebagai cadangan.
        "outbounds": [outbound],
    }


# ---------- proses ----------

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def stop_process(proc, wait=5):
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(wait)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def xray_path():
    for candidate in (ROOT / "bin" / XRAY, shutil.which("xray")):
        if candidate and os.access(candidate, os.X_OK):
            return str(candidate)
    raise SekatError("Mesin Xray tidak ditemukan di folder bin.")


class Tunnel:
    def __init__(self, profile, secret=""):
        self.profile, self.secret = profile, secret or ""
        self.port = free_port()
        self.proc = None
        self.log = RUNTIME / f"{profile.id}.log"

    def ssh_command(self):
        p = self.profile
        cmd = ["ssh", "-N", "-D", f"127.0.0.1:{self.port}"]
        for opt in ("ExitOnForwardFailure=yes", "ServerAliveInterval=15", "ServerAliveCountMax=3",
                    "ConnectTimeout=15", "StrictHostKeyChecking=accept-new", "ControlMaster=no",
                    "ControlPath=none", "RemoteCommand=none", "ForwardAgent=no",
                    "NumberOfPasswordPrompts=1"):
            cmd += ["-o", opt]
        if not self.secret:
            cmd += ["-o", "BatchMode=yes"]
        if p.port:
            cmd += ["-p", str(p.port)]
        if p.key:
            cmd += ["-i", p.key, "-o", "IdentitiesOnly=yes"]
        if p.user:
            cmd += ["-l", p.user]
        return cmd + ["--", p.host.strip("[]")]

    def start(self):
        """Panggil dari thread utama."""
        RUNTIME.mkdir(parents=True, exist_ok=True, mode=0o700)
        env, feed = dict(os.environ), None
        if self.profile.kind == "ssh":
            cmd = self.ssh_command()
            if self.secret:
                env |= {"SSH_ASKPASS": os.environ.get("SEKAT_ASKPASS") or str(ASKPASS_PATH),
                        "SSH_ASKPASS_REQUIRE": "force", "SEKAT_ASKPASS_ID": self.profile.id}
        else:
            # Konfigurasi (berisi sandi) lewat stdin, tidak pernah ditulis ke disk.
            cmd = [xray_path(), "run", "-c", "stdin:"]
            feed = json.dumps(xray_config(self.profile, self.secret, self.port)).encode()
        with open(self.log, "wb") as log:
            self.proc = spawn(
                cmd, stdin=subprocess.PIPE if feed else subprocess.DEVNULL,
                stdout=log, stderr=log, env=env)
        if feed:
            try:
                self.proc.stdin.write(feed)
                self.proc.stdin.close()
            except OSError:
                pass

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def wait_ready(self, timeout=25):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if not self.alive():
                raise SekatError(self.explain())
            try:
                socket.create_connection(("127.0.0.1", self.port), 0.5).close()
                return
            except OSError:
                time.sleep(0.15)
        raise SekatError("Server tidak menjawab dalam waktu yang wajar.")

    def check(self):
        """Buktikan internet terjangkau LEWAT jalur ini. Mengembalikan (ip, negara)."""
        return check_internet(self.port, self.explain)

    def explain(self):
        try:
            text = self.log.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        known = [
            ("Permission denied", "Server menolak login. Periksa pengguna, kunci, atau sandinya."),
            ("REMOTE HOST IDENTIFICATION HAS CHANGED",
             "Identitas server berubah dari yang dikenal. Pastikan server ini benar sebelum lanjut."),
            ("Could not resolve hostname", "Alamat server tidak ditemukan."),
            ("Connection refused", "Server menolak sambungan. Periksa alamat dan port."),
            ("timed out", "Server tidak menjawab. Periksa alamat, port, atau firewall."),
            ("Host key verification failed", "Identitas server tidak bisa dipastikan."),
        ]
        for needle, message in known:
            if needle.lower() in text.lower():
                return message
        if self.profile.kind != "ssh" and self.alive():
            return "Server tidak bisa dipakai. Periksa alamat, port, dan loginnya."
        lines = [line for line in text.strip().splitlines() if line.strip()]
        return "Sambungan gagal. " + (lines[-1][-300:] if lines else "Periksa alamat dan loginnya.")

    def stop(self):
        stop_process(self.proc)
        try:
            self.log.unlink(missing_ok=True)
        except OSError:
            pass


def check_internet(port=None, explain=None):
    cmd = ["curl", "-q", "-sS", "--max-time", "20", *CURL_OPTIONS]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    if port:
        cmd += ["--proxy", f"socks5h://127.0.0.1:{port}"]
    r = subprocess.run([*cmd, CHECK_URL], capture_output=True, text=True, env=env,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise SekatError(explain() if explain else "Internet tidak terjangkau.")
    info = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    return info.get("ip", "?"), info.get("loc", "?")


def installed_browsers():
    found = {key: (label, find_browser(key)) for key, (label, _) in BROWSERS.items()}
    return {key: value for key, value in found.items() if value[1]}


def browser_command(profile, port=None):
    found = installed_browsers()
    if profile.browser not in found:
        raise SekatError(f"{BROWSERS[profile.browser][0]} tidak terpasang.")
    cmd = [found[profile.browser][1], f"--user-data-dir={profile.dir}", "--no-first-run",
           "--no-default-browser-check", f"--window-name={profile.name}"]
    if port:
        cmd += [
            f"--proxy-server=socks5://127.0.0.1:{port}",
            "--proxy-bypass-list=<-loopback>",
            # Tanpa ini WebRTC (panggilan video) bisa membocorkan IP asli.
            "--webrtc-ip-handling-policy=disable_non_proxied_udp",
            "--disable-quic",
        ]
    else:
        cmd += ["--no-proxy-server"]
    return cmd + [profile.url or "about:blank"]


def launch_browser(profile, port=None):
    """Panggil dari thread utama."""
    if profile_in_use(profile.dir):
        raise SekatError("Peramban profil ini masih terbuka. Tutup jendelanya dulu.")
    cmd = browser_command(profile, port)
    profile.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    return spawn(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                 stderr=subprocess.DEVNULL)


class Session:
    """Satu profil yang sedang dibuka: jalur + peramban + sambung ulang otomatis."""
    def __init__(self, profile, secret=""):
        self.profile = profile
        self.tunnel = Tunnel(profile, secret) if profile.kind != "direct" else None
        self.browser = None
        self.state = "connecting"
        self.info = None
        self.stopped = False
        self.retry_at = 0
        self.fails = 0
        self.started = 0

    def start(self):
        if profile_in_use(self.profile.dir):
            raise SekatError("Peramban profil ini masih terbuka. Tutup jendelanya dulu.")
        if self.tunnel:
            self.tunnel.start()
            self.started = time.monotonic()

    def verify(self):
        """Boleh dari thread lain."""
        if self.tunnel:
            self.tunnel.wait_ready()
            self.info = self.tunnel.check()

    def open_browser(self):
        self.browser = launch_browser(self.profile, self.tunnel.port if self.tunnel else None)
        self.state = "open"

    def tick(self):
        """Panggil berkala dari thread utama. False kalau sesi sudah selesai."""
        if self.stopped:
            return False
        if self.browser is None:
            return True
        if self.browser.poll() is not None:
            self.stop()
            return False
        if self.tunnel:
            now = time.monotonic()
            if self.tunnel.alive():
                if self.state == "open" or now - self.started > 5:
                    self.state = "open"
                    if now - self.started > 60:
                        self.fails = 0
            elif self.state == "open":
                # Peramban tetap menunjuk ke port ini, jadi lalu lintas berhenti, bukan bocor.
                self.state = "reconnecting"
                self.fails += 1
                self.retry_at = now + min(2 ** self.fails, 30)
            elif now >= self.retry_at:
                self.fails += 1
                self.retry_at = now + min(2 ** self.fails, 30)
                self.tunnel.start()
                self.started = now
        return True

    def stop(self):
        self.stopped = True
        self.state = "closed"
        if self.browser and self.browser.poll() is None:
            ask_browser_to_close(self.browser)
            try:
                self.browser.wait(8)
            except subprocess.TimeoutExpired:
                stop_process(self.browser)
        if self.tunnel:
            self.tunnel.stop()
