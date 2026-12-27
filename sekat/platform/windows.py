import ctypes
import os
import subprocess
import winreg
from ctypes import wintypes
from pathlib import Path

CONFIG = Path(os.environ["APPDATA"]) / "Sekat"
DATA = Path(os.environ["LOCALAPPDATA"]) / "Sekat"
RUNTIME = DATA / "run"
SECRETS = DATA / "secrets"
XRAY = "xray.exe"
ASKPASS = "sekat-askpass.exe"
# Tanpa ini curl Windows memeriksa pencabutan sertifikat DI LUAR jalur profil.
CURL_OPTIONS = ["--ssl-no-revoke"]
VAULT = "penyimpanan terenkripsi Windows"
BROWSERS = {
    "chrome": ("Google Chrome", ["chrome.exe", r"Google\Chrome\Application\chrome.exe"]),
    "brave": ("Brave", ["brave.exe", r"BraveSoftware\Brave-Browser\Application\brave.exe"]),
    "chromium": ("Chromium", ["", r"Chromium\Application\chrome.exe"]),
}

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)


def find_browser(key):
    exe, relative = BROWSERS[key][1]
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE) if exe else ():
        try:
            path = winreg.QueryValue(
                hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + exe)
        except OSError:
            continue
        path = path.strip('"')
        if os.path.isfile(path):
            return path
    for base in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        path = os.path.join(os.environ.get(base, ""), relative)
        if os.path.isabs(path) and os.path.isfile(path):
            return path
    return None


# ---------- proses ----------

class _BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("Basic", _BasicLimits), ("IoInfo", ctypes.c_uint64 * 6),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
kernel32.CreateJobObjectW.restype = wintypes.HANDLE
kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                             wintypes.DWORD]
kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
kernel32.GetCurrentProcess.restype = wintypes.HANDLE
_job = None


def _join_job():
    """Masukkan Sekat sendiri ke sebuah Job. Semua anaknya ikut, dan ikut mati bersamanya."""
    global _job
    if _job:
        return
    job = kernel32.CreateJobObjectW(None, None)
    limits = _ExtendedLimits()
    limits.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if (not job
            or not kernel32.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits))
            or not kernel32.AssignProcessToJobObject(job, kernel32.GetCurrentProcess())):
        raise ctypes.WinError(ctypes.get_last_error())
    _job = job  # Sengaja tidak pernah ditutup; Windows menutupnya saat Sekat mati.


def spawn(cmd, **options):
    _join_job()
    return subprocess.Popen(cmd, creationflags=subprocess.CREATE_NO_WINDOW, **options)


def ask_browser_to_close(proc):
    # Tanpa /F, taskkill mengirim pesan tutup biasa, jadi peramban sempat menyimpan login.
    subprocess.run(["taskkill", "/PID", str(proc.pid)], capture_output=True,
                   creationflags=subprocess.CREATE_NO_WINDOW)


def profile_in_use(folder):
    """Peramban memegang 'lockfile' tanpa berbagi selama folder profil dipakai."""
    try:
        with open(folder / "lockfile", "rb"):
            return False
    except PermissionError:
        return True
    except OSError:
        return False


# ---------- sandi: DPAPI, hanya bisa dibuka oleh akun Windows ini ----------

class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


for _f in (crypt32.CryptProtectData, crypt32.CryptUnprotectData):
    _f.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Blob)]
    _f.restype = wintypes.BOOL
kernel32.LocalFree.argtypes = [ctypes.c_void_p]


def _crypt(function, raw):
    buffer = ctypes.create_string_buffer(raw, len(raw))
    source = _Blob(len(raw), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    result = _Blob()
    # 1 = CRYPTPROTECT_UI_FORBIDDEN
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        kernel32.LocalFree(result.data)


def secret_get(profile_id):
    try:
        return _crypt(crypt32.CryptUnprotectData, (SECRETS / profile_id).read_bytes()).decode()
    except FileNotFoundError:
        return ""


def secret_put(profile_id, value):
    path = SECRETS / profile_id
    if not value:
        path.unlink(missing_ok=True)
        return
    SECRETS.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(_crypt(crypt32.CryptProtectData, value.encode()))
    os.replace(tmp, path)
