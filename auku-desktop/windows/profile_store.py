# SPDX-License-Identifier: GPL-3.0-or-later
"""One encrypted JSON object per file. The caller chooses the path and serializes writers."""
import ctypes as ct
from ctypes import wintypes as wt
import hashlib
import json
import os
from pathlib import Path
import tempfile

MAX_BYTES = 8 * 1024 * 1024  # Includes framing and DPAPI overhead on disk.
_MAGIC = b"auku_\x01"
_UI_FORBIDDEN = 1


class _Blob(ct.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ct.c_void_p)]


_PBlob = ct.POINTER(_Blob)
_crypt = ct.WinDLL("crypt32.dll", use_last_error=True)
_protect = _crypt.CryptProtectData
_unprotect = _crypt.CryptUnprotectData
for _func, _description in ((_protect, wt.LPCWSTR), (_unprotect, ct.POINTER(wt.LPWSTR))):
    _func.argtypes = [_PBlob, _description, _PBlob, ct.c_void_p, ct.c_void_p, wt.DWORD, _PBlob]
    _func.restype = wt.BOOL
_free = ct.WinDLL("kernel32.dll", use_last_error=True).LocalFree
_free.argtypes = [ct.c_void_p]
_free.restype = ct.c_void_p


def _dpapi(func, data: bytes) -> bytes:
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Invalid profile size.")
    buf = ct.create_string_buffer(data, len(data))
    src = _Blob(len(data), ct.addressof(buf))
    dst = _Blob()
    try:
        # Keep user scope. No machine-wide key, prompts or stored description.
        if not func(ct.byref(src), None, None, None, None, _UI_FORBIDDEN, ct.byref(dst)):
            raise ct.WinError(ct.get_last_error())
        if not dst.pbData or not 0 < dst.cbData <= MAX_BYTES:
            raise ValueError("Invalid profile size.")
        return ct.string_at(dst.pbData, dst.cbData)
    finally:
        ct.memset(src.pbData, 0, src.cbData)
        if dst.pbData:
            ct.memset(dst.pbData, 0, dst.cbData)
            _free(dst.pbData)


def load(path: Path) -> dict:
    """Return {} only for a missing profile or an explicitly saved empty object."""
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return {}
    if len(raw) > MAX_BYTES or not raw.startswith(_MAGIC):
        raise ValueError("Unrecognized or oversized profile.")
    # Check the whole frame for accidental damage, including trailing bytes.
    # DPAPI provides the keyed integrity check.
    blob = raw[len(_MAGIC):-32]
    if not blob or hashlib.sha256(blob).digest() != raw[-32:]:
        raise ValueError("Damaged profile.")
    obj = json.loads(_dpapi(_unprotect, blob).decode("utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("Expected a profile object.")
    return obj


def save(path: Path, data: dict) -> None:
    """Write ciphertext beside the target, flush it, then replace in one operation."""
    if not isinstance(data, dict):
        raise TypeError("Expected a profile object.")
    path = Path(path)
    plain = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    blob = _dpapi(_protect, plain)
    frame = _MAGIC + blob + hashlib.sha256(blob).digest()
    if len(frame) > MAX_BYTES:
        raise ValueError("Profile exceeds the 8 MiB limit.")
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = tempfile.NamedTemporaryFile(dir=path.parent, prefix=".auku-", delete=False)
    tmp = Path(staged.name)
    try:
        with staged as stream:
            stream.write(frame)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
