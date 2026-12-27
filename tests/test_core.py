"""Uji nyata di dalam laptop: server SSH, VLESS, dan proxy sementara dibuat sendiri."""
import getpass
import importlib.util
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

WINDOWS = sys.platform == "win32"
TMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ |= {"XDG_CONFIG_HOME": TMP.name + "/c", "XDG_DATA_HOME": TMP.name + "/d",
               "XDG_RUNTIME_DIR": TMP.name + "/r",
               "APPDATA": TMP.name + "/c", "LOCALAPPDATA": TMP.name + "/d"}
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sekat import core  # noqa: E402
from sekat import platform as system  # noqa: E402
from sekat.core import Profile, SekatError, Tunnel  # noqa: E402

UID = "11111111-2222-4333-8444-555555555555"
PBK = "Z84J2IelR9ch3k8VtlVhhs5ycBUlXA7wHBWcBrjqnAw"


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ip=1.2.3.4\nloc=ID\n")

    def log_message(self, *a):
        pass


class Parsing(unittest.TestCase):
    def test_proxy(self):
        self.assertEqual(core.parse_proxy("a.b:80:u:p:x"), (None, "a.b", 80, "u", "p:x"))
        self.assertEqual(core.parse_proxy("socks5://u:p%40@h:1"), ("socks", "h", 1, "u", "p@"))
        for bad in ("a", "a:b", "ftp://x:1", "a:1:u"):
            with self.assertRaises(SekatError):
                core.parse_proxy(bad)

    def test_vless_accepted_by_xray(self):
        base = f"vless://{UID}@example.com:443?"
        for q in ("security=tls&sni=a.com&fp=firefox&alpn=h2,http/1.1&flow=xtls-rprx-vision",
                  f"security=reality&pbk={PBK}&sid=ab12&sni=a.com&spx=%2F&flow=xtls-rprx-vision",
                  "security=tls&type=ws&path=%2Fx%3Fed%3D2048&host=a.com",
                  "security=tls&type=grpc&serviceName=s&mode=multi",
                  "security=tls&type=xhttp&path=%2Fx&mode=auto",
                  "security=tls&type=httpupgrade&path=%2Fx"):
            cfg = core.xray_config(Profile(kind="vless"), base + q + "#n", 1080)
            r = subprocess.run([core.xray_path(), "run", "-test", "-c", "stdin:"],
                               input=json.dumps(cfg), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, q + r.stdout + r.stderr)

    def test_bad_vless(self):
        for bad in ("", "vmess://x", "vless://x@h:1", f"vless://{UID}@h",
                    f"vless://{UID}@h:1?security=reality", f"vless://{UID}@h:1?type=kcp"):
            with self.assertRaises(SekatError):
                core.parse_vless(bad)

    def test_validate_and_store(self):
        for bad in (Profile(), Profile(name="a", url="ftp://x"),
                    Profile(name="a", kind="ssh", host="-oProxyCommand=x"),
                    Profile(name="a", kind="socks", host="h")):
            with self.assertRaises(SekatError):
                bad.validate()
        p = Profile(name="a", url="muse.ai")
        p.validate()
        self.assertEqual(p.url, "https://muse.ai")
        store = core.Store()
        store.put(p)
        self.assertEqual(core.Store().profiles, [p])
        if not WINDOWS:
            self.assertEqual(store.path.stat().st_mode & 0o777, 0o600)

    @unittest.skipUnless(WINDOWS, "khusus Windows")
    def test_windows_secret(self):
        from sekat import secrets
        long_link = "vless://" + "x" * 5000 + "é"
        secrets.put("a" * 12, "n", long_link)
        self.assertEqual(secrets.get("a" * 12), long_link)
        self.assertNotIn(b"xxxxxxxx", (system.SECRETS / ("a" * 12)).read_bytes())
        secrets.put("a" * 12, "n", "")
        self.assertEqual(secrets.get("a" * 12), "")


class Tunnels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        cls.addClassCleanup(web.shutdown)
        core.CHECK_URL = f"http://127.0.0.1:{web.server_port}/"
        cls.ports = {k: core.free_port() for k in ("vless", "socks", "http", "ssh", "pyssh")}
        account = [{"user": "u", "pass": "p"}]
        config = {"log": {"loglevel": "warning"}, "outbounds": [{
            "protocol": "freedom", "settings": {"finalRules": [{"action": "allow"}]}}], "inbounds": [
            {"listen": "127.0.0.1", "port": cls.ports["vless"], "protocol": "vless",
             "settings": {"clients": [{"id": UID}], "decryption": "none"},
             "streamSettings": {"network": "ws", "wsSettings": {"path": "/x"}}},
            {"listen": "127.0.0.1", "port": cls.ports["socks"], "protocol": "socks",
             "settings": {"auth": "password", "accounts": account}},
            {"listen": "127.0.0.1", "port": cls.ports["http"], "protocol": "http",
             "settings": {"accounts": account}}]}
        d = Path(TMP.name)
        (d / "server.json").write_text(json.dumps(config))
        cls.run_server([core.xray_path(), "run", "-c", str(d / "server.json")])
        for name in ("host", "client"):
            subprocess.run(["ssh-keygen", "-qt", "ed25519", "-N", "", "-f", str(d / name)], check=True)
        (d / "auth").write_text((d / "client.pub").read_text())
        (d / "sshd").write_text(
            f"Port {cls.ports['ssh']}\nListenAddress 127.0.0.1\nHostKey {d}/host\n"
            f"AuthorizedKeysFile {d}/auth\nStrictModes no\nUsePAM no\nPidFile none\n"
            "PasswordAuthentication no\nKbdInteractiveAuthentication no\n")
        if not WINDOWS:
            cls.run_server(["/usr/bin/sshd", "-D", "-e", "-f", str(d / "sshd")])
        if importlib.util.find_spec("asyncssh"):
            cls.run_server([sys.executable, str(Path(__file__).with_name("ssh_server.py")),
                            str(cls.ports["pyssh"]), str(d / "host"), str(d / "auth"), "s4ndi b"])
        time.sleep(2.5)

    @classmethod
    def run_server(cls, cmd):
        p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.addClassCleanup(core.stop_process, p)
        return p

    def go(self, profile, secret=""):
        t = Tunnel(profile, secret)
        # Jangan sentuh known_hosts milik pengguna.
        original = t.ssh_command
        t.ssh_command = lambda: ["ssh", "-F", "none", "-o", f"UserKnownHostsFile={Path(TMP.name).as_posix()}/known",
                                 *original()[1:]]
        t.start()
        self.addCleanup(t.stop)
        t.wait_ready()
        return t.check()

    def test_vless(self):
        link = f"vless://{UID}@127.0.0.1:{self.ports['vless']}?type=ws&path=%2Fx"
        self.assertEqual(self.go(Profile(kind="vless"), link), ("1.2.3.4", "ID"))

    def test_proxy_auth(self):
        for kind in ("socks", "http"):
            p = Profile(kind=kind, host="127.0.0.1", port=self.ports[kind], user="u")
            self.assertEqual(self.go(p, "p"), ("1.2.3.4", "ID"))
            with self.assertRaises(SekatError):
                self.go(p, "salah")

    @unittest.skipUnless(importlib.util.find_spec("asyncssh"), "butuh asyncssh")
    def test_ssh_password(self):
        p = Profile(kind="ssh", host="127.0.0.1", port=self.ports["pyssh"], user="u",
                    key=TMP.name + "/tidak-ada")
        if WINDOWS:  # askpass asli dari paket, membaca sandi terenkripsi
            from sekat import secrets
            secrets.put(p.id, "uji", "s4ndi b")
        else:
            stub = Path(TMP.name) / "askpass"
            stub.write_text("#!/bin/sh\necho 's4ndi b'\n")
            stub.chmod(0o700)
            os.environ["SEKAT_ASKPASS"] = str(stub)
            self.addCleanup(os.environ.pop, "SEKAT_ASKPASS")
        self.assertEqual(self.go(p, "s4ndi b"), ("1.2.3.4", "ID"))

    def test_ssh(self):
        p = Profile(kind="ssh", host="127.0.0.1", port=self.ports["pyssh" if WINDOWS else "ssh"],
                    user=getpass.getuser(), key=TMP.name + "/client")
        self.assertEqual(self.go(p), ("1.2.3.4", "ID"))
        p.key = TMP.name + "/host"
        with self.assertRaisesRegex(SekatError, "menolak login"):
            self.go(p)

    def test_dead_server_never_falls_back(self):
        p = Profile(kind="socks", host="127.0.0.1", port=core.free_port())
        with self.assertRaises(SekatError):
            self.go(p)

    def test_reconnects_on_same_port(self):
        p = Profile(kind="socks", host="127.0.0.1", port=self.ports["socks"], user="u")
        s = core.Session(p, "p")
        s.start()
        self.addCleanup(s.stop)
        s.verify()
        s.browser = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        s.state, port = "open", s.tunnel.port
        s.tunnel.proc.kill()
        s.tunnel.proc.wait()
        s.tick()
        self.assertEqual(s.state, "reconnecting")
        with self.assertRaises(SekatError):
            core.check_internet(port)
        end = time.monotonic() + 15
        while s.state != "open" and time.monotonic() < end:
            s.tick()
            time.sleep(0.2)
        self.assertEqual((s.state, s.tunnel.port), ("open", port))
        self.assertEqual(s.tunnel.check(), ("1.2.3.4", "ID"))
        s.browser.kill()
        s.browser.wait()
        self.assertFalse(s.tick())
        self.assertFalse(s.tunnel.alive())


if __name__ == "__main__":
    unittest.main()
