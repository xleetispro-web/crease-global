"""Local Windows account helper for the installed Crease Global key-only login.
No listener, key arguments, environment-based profile selection or plaintext backup.
"""
import ctypes
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import stat
import sys
import time
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from ctypes import wintypes as w

import bootstrap
import tls_settings
import vault

ROOT = Path(sys.executable).resolve().parents[1]
PROFILE = ROOT / "private"
KEY = "owner.dpapi"
RECOVERY = "owner-rotation-recovery.dpapi"
TITLE = "Crease Global  |  Private owner access"


class Refused(Exception):
    pass


def regular(path, directory=False):
    meta = path.lstat()
    valid = stat.S_ISDIR(meta.st_mode) if directory else stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1
    if not valid or getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise Refused("Check the installation and its private folder. Links are not supported.")


@contextmanager
def database(base, writing=False):
    regular(base, True)
    path = base / "crease.db"
    regular(path)
    if (base / "restore-review.pending").exists():
        raise Refused("Complete the existing restore review first.")
    with closing(sqlite3.connect(path.resolve().as_uri() + ("?mode=rw" if writing else "?mode=ro"),
                                 uri=True, timeout=8)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA user_version").fetchone() != (2,):
            raise Refused("Unexpected application database version.")
        if writing:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
        else:
            db.execute("BEGIN")
        yield db


def identity(db):
    rows = db.execute("SELECT name, token FROM users WHERE role='owner'").fetchall()
    if len(rows) != 1 or not rows[0][0]:
        raise Refused("The database must have one existing owner. No account will be created.")
    return rows[0]


def matches(value, digest):
    return (bool(re.fullmatch("[a-zA-Z0-9_-]{43}", value)) and
            hmac.compare_digest(hashlib.sha256(value.encode("ascii")).hexdigest(), digest))


def verify_file(path, digest):
    regular(path)
    if path.stat().st_size > 8192:
        raise Refused("The encrypted key file failed verification.")
    value = vault.read(path)
    if not matches(value, digest):
        raise Refused("The Windows-protected key does not match this installation. Reset stopped.")
    return value


def inspect(base):
    with database(base) as db:
        name, digest = identity(db)
        verify_file(base / KEY, digest)
        return name, digest


def durable(path, data):
    with path.open("xb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())


def reconcile(base):
    """After interruption, restore only the encrypted key matching SQLite's committed hash."""
    previous = base / RECOVERY
    if not os.path.lexists(previous):
        return
    with database(base, True) as db:
        if not os.path.lexists(previous):
            return
        regular(previous)
        _, digest = identity(db)
        current = base / KEY
        regular(current)
        try:
            verify_file(current, digest)
        except (Refused, OSError, UnicodeError):
            verify_file(previous, digest)
            os.replace(previous, current)
            verify_file(current, digest)
        else:
            previous.unlink()
        db.commit()


def rotate(base, expected):
    """Requires a matching DPAPI key. Only called after local confirmation."""
    current, previous = base / KEY, base / RECOVERY
    pending = None
    try:
        with database(base, True) as db:
            name, digest = identity(db)
            if (name, digest) != expected or os.path.lexists(previous):
                raise Refused("Owner information changed. Reopen this window.")
            verify_file(current, digest)
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND lower(tbl_name)='users'").fetchone():
                raise Refused("Unexpected account triggers. Reset stopped.")
            replacement = secrets.token_urlsafe(32)
            updated = hashlib.sha256(replacement.encode("ascii")).hexdigest()
            encrypted = vault.transform(replacement.encode("ascii"), True)
            with NamedTemporaryFile(dir=base, prefix="owner-stage-", suffix=".dpapi", delete=False) as out:
                pending = Path(out.name)
                out.write(encrypted)
                out.flush()
                os.fsync(out.fileno())
            verify_file(pending, updated)
            durable(previous, current.read_bytes())
            verify_file(previous, digest)
            count = db.execute("UPDATE users SET token=? WHERE name=? AND token=? AND role='owner'",
                               (updated, name, digest)).rowcount
            if count != 1 or identity(db) != (name, updated):
                raise Refused("Could not safely update this account.")
            os.replace(pending, current)
            verify_file(current, updated)
            db.commit()
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)
        reconcile(base)
    if inspect(base) != (name, updated):
        raise Refused("Reopen this tool to verify the saved key.")


def dialog(body, confirm=False, warning=False):
    flags = 0x10000 | 0x40000 | (0x30 if warning else 0x40)
    if confirm:
        flags |= 0x101  # OK / Cancel with Cancel as default
    return ctypes.windll.user32.MessageBoxW(None, body, TITLE, flags) == 1


class Clipboard:
    """Request exclusion from Windows history and sync. Clear only our own unchanged item."""
    def __init__(self):
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.user.GetClipboardSequenceNumber.restype = w.DWORD
        self.user.RegisterClipboardFormatW.argtypes = [w.LPCWSTR]
        self.user.SetClipboardData.argtypes = [w.UINT, w.HANDLE]
        self.user.SetClipboardData.restype = w.HANDLE
        self.user.OpenClipboard.argtypes = [w.HWND]
        self.user.CreateWindowExW.restype = w.HWND
        self.user.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
        self.user.DestroyWindow.argtypes = [w.HWND]
        self.kernel.GlobalAlloc.argtypes = [w.UINT, ctypes.c_size_t]
        self.kernel.GlobalAlloc.restype = w.HGLOBAL
        self.kernel.GlobalLock.argtypes = [w.HGLOBAL]
        self.kernel.GlobalLock.restype = w.LPVOID
        self.kernel.GlobalUnlock.argtypes = [w.HGLOBAL]
        self.kernel.GlobalFree.argtypes = [w.HGLOBAL]
        self.kernel.GlobalFree.restype = w.HGLOBAL

    @contextmanager
    def opened(self):
        win = self.user.CreateWindowExW(0, "STATIC", "", 0, 0, 0, 0, 0, -3, None, None, None)
        if not win:
            raise OSError()
        try:
            for _ in range(60):
                if self.user.OpenClipboard(win):
                    break
                time.sleep(0.05)
            else:
                raise Refused("Clipboard busy. Clear it manually if you copied a key.")
            try:
                yield
            finally:
                self.user.CloseClipboard()
        finally:
            self.user.DestroyWindow(win)

    def put(self, fmt, data):
        if not fmt:
            raise OSError()
        mem = self.kernel.GlobalAlloc(0x42, len(data))
        if not mem:
            raise OSError()
        try:
            ptr = self.kernel.GlobalLock(mem)
            if not ptr:
                raise OSError()
            ctypes.memmove(ptr, data, len(data))
            self.kernel.GlobalUnlock(mem)
            if not self.user.SetClipboardData(fmt, mem):
                raise OSError()
        except BaseException:
            self.kernel.GlobalFree(mem)
            raise

    def copy(self, key):
        with self.opened():
            if not self.user.EmptyClipboard():
                raise OSError()
            for name in ("ExcludeClipboardContentFromMonitorProcessing", "CanIncludeInClipboardHistory",
                         "CanUploadToCloudClipboard"):
                self.put(self.user.RegisterClipboardFormatW(name), bytes(4))
            self.put(13, (key + "\0").encode("utf-16le"))
            return self.user.GetClipboardSequenceNumber()

    def clear(self, serial):
        with self.opened():
            if serial == self.user.GetClipboardSequenceNumber() and not self.user.EmptyClipboard():
                raise Refused("Please clear your clipboard manually.")


def run(mode, base):
    if mode not in ("signin", "reset"):
        raise Refused("Open the owner sign-in or reset shortcut.")
    reconcile(base)
    account = inspect(base)
    label = "Owner account    " + account[0] + "\n\n"
    if mode == "reset":
        if not dialog(label + "Replace this account’s access key?\n\n"
                      "The current key and its sessions will stop working. This is only needed if you want a new key."
                      "\n\nFor ordinary sign-in, select Cancel and use Owner sign-in.cmd.", True, True):
            return
        if not dialog("Confirm owner key reset\n\nWindows will protect a new random key for this same account. "
                      "Your API credentials, settings and other accounts will stay unchanged.\n\n"
                      "Select OK to replace the key now.", True, True):
            return
        rotate(base, account)
        dialog("The owner key has been replaced. Use Owner sign-in.cmd to sign in with the new key.")
        return
    gateway = tls_settings.load(base)
    if not gateway.ready():
        dialog(label + "The private server is offline. Open Start.cmd in your CreaseGlobal folder.", warning=True)
        return
    if not dialog(label + "This account uses an access key. No username is needed.\n\n"
                  "Select OK to copy your key for 45 seconds. This replaces the clipboard. Other local apps "
                  "may read it. Use only on a trusted PC.\n\n"
                  "Paste with Ctrl+V into Access key at " + gateway.origin + " and select Sign in."
                  "\n\nCancel leaves the clipboard unchanged.", True):
        return
    if not gateway.ready() or inspect(base) != account:
        raise Refused("The server or account changed. Reopen the tool.")
    clipboard = Clipboard()
    serial = clipboard.copy(verify_file(base / KEY, account[1]))
    try:
        time.sleep(45)
    finally:
        clipboard.clear(serial)


if __name__ == "__main__":
    try:
        if bootstrap.ROOT != ROOT or len(sys.argv) != 2:
            raise Refused("Open this tool with the installed Crease Global runtime.")
        bootstrap.verify_app()
        run(sys.argv[1], PROFILE)
    except Refused as exc:
        dialog(str(exc), warning=True)
        raise SystemExit(1)
    except Exception:
        dialog("Unable to verify owner access. Use the original Windows account and reopen this tool. "
               "If a reset was interrupted, reopening checks the encrypted recovery copy.", warning=True)
        raise SystemExit(1)
