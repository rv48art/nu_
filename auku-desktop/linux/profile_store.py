# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux per-user profiles. Keep profile.key and memory.dat together when backing up.
Use one writer (the UI holds a QLockFile). Other processes running as this user
can read both files. A separate account or a locked disk offers further isolation.
"""
from contextlib import contextmanager
import ctypes as ct
import json
import os
from pathlib import Path
import stat

MAX_BYTES = 8 * 1024 * 1024
_MAGIC = b"auku_linux\x01"
_KEY, _NONCE, _MAC = 32, 24, 16  # libsodium crypto_secretbox constants
_HEADER = len(_MAGIC) + _NONCE
_sodium = ct.CDLL("libsodium.so.23")
_sodium.sodium_init.argtypes = []
_sodium.sodium_init.restype = ct.c_int
if _sodium.sodium_init() < 0:
    raise RuntimeError("Could not initialize libsodium.")
_seal = _sodium.crypto_secretbox_easy
_open = _sodium.crypto_secretbox_open_easy
for _func in (_seal, _open):
    _func.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_ulonglong, ct.c_char_p, ct.c_char_p]
    _func.restype = ct.c_int


def _decrypt(frame, key):
    if not frame.startswith(_MAGIC) or len(frame) <= _HEADER + _MAC:
        raise ValueError("Invalid auku_ profile.")
    nonce, ciphertext = frame[len(_MAGIC):_HEADER], frame[_HEADER:]
    plain = ct.create_string_buffer(len(ciphertext) - _MAC)
    if _open(plain, ciphertext, len(ciphertext), nonce, key) != 0:
        raise ValueError("Wrong profile key or damaged profile.")
    data = json.loads(plain.raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected a profile object.")
    return data


@contextmanager
def _directory(folder, create):
    """Walk directory descriptors so a link in any path component is refused."""
    path = folder.absolute()
    if path.anchor != "/" or ".." in path.parts:
        raise ValueError("Invalid profile directory.")
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open("/", flags)
    try:
        for name in path.parts[1:]:
            try:
                child = os.open(name, flags, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                try:
                    os.mkdir(name, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
                child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise PermissionError("The auku_ directory must be private (0700).")
        yield fd
    finally:
        os.close(fd)


def _read(folder, name, limit):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
    with os.fdopen(os.open(name, flags, dir_fd=folder), "rb") as stream:
        info = os.fstat(stream.fileno())
        if (info.st_uid != os.geteuid() or info.st_nlink != 1
                or not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600):
            raise PermissionError("Expected a private regular file (0600).")
        data = stream.read(limit + 1)
        if not 0 < len(data) <= limit:
            raise ValueError("Invalid file length.")
        return data


def _write(folder, name, data, *, new_key=False):
    """Stage privately, commit by link (new key only) or rename, sync the directory."""
    tmp = ".auku-" + os.urandom(16).hex()
    fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=folder)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if new_key:
            os.link(tmp, name, src_dir_fd=folder, dst_dir_fd=folder, follow_symlinks=False)
        else:
            os.replace(tmp, name, src_dir_fd=folder, dst_dir_fd=folder)
    finally:
        try:
            os.unlink(tmp, dir_fd=folder)
        except FileNotFoundError:
            pass
    os.fsync(folder)


def _key(create):
    home = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    if not home.is_absolute():
        raise ValueError("XDG_CONFIG_HOME must be absolute.")
    with _directory(home / "nu_" / "auku_", create) as folder:
        try:
            key = _read(folder, "profile.key", _KEY)
        except FileNotFoundError:
            if not create:
                raise
            key = os.urandom(_KEY)
            _write(folder, "profile.key", key, new_key=True)
        if len(key) != _KEY:
            raise ValueError("Damaged profile key.")
        return key


def load(path: Path) -> dict:
    path = Path(path)
    try:
        with _directory(path.parent, False) as folder:
            frame = _read(folder, path.name, MAX_BYTES)
    except FileNotFoundError:
        return {}
    # A missing key for an existing profile must never be treated as a fresh start.
    return _decrypt(frame, _key(False))


def save(path: Path, data: dict) -> None:
    if not isinstance(data, dict):
        raise TypeError("Expected a profile object.")
    path = Path(path)
    plain = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    if len(plain) + _HEADER + _MAC > MAX_BYTES:
        raise ValueError("Profile exceeds the 8 MiB limit.")
    with _directory(path.parent, True) as folder:
        try:
            old = _read(folder, path.name, MAX_BYTES)
        except FileNotFoundError:
            key = _key(True)
        else:
            key = _key(False)
            _decrypt(old, key)  # Preserve an unreadable profile if the key changes.
        nonce = os.urandom(_NONCE)
        ciphertext = ct.create_string_buffer(len(plain) + _MAC)
        if _seal(ciphertext, plain, len(plain), nonce, key) != 0:
            raise ValueError("Could not encrypt profile.")
        _write(folder, path.name, _MAGIC + nonce + ciphertext.raw)
