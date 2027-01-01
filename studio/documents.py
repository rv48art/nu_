"""Bounded source reads and private, same-directory replacements for Studio."""
from pathlib import Path
import os
import stat
import tempfile


def read_source(name, limit):
    path = Path(name)
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError('Choose a regular source file')
    with path.open('rb') as src:
        data = src.read(limit + 1)
    if len(data) > limit:
        raise ValueError('File exceeds 2 MiB')
    if data.startswith(b'NUS1'):
        raise ValueError('This is a nu_ game save. Open it in the game.')
    return data.decode('utf-8-sig')


def replace_document(name, data):
    path = Path(name)
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError('Choose a regular file for saving')
    if path.suffix.lower() == '.nus' and path.exists():
        with path.open('rb') as previous:
            if previous.read(4) == b'NUS1':
                raise ValueError('This is a nu_ game save. Choose a different name for the program.')
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(prefix='.nu-save-', dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        temporary = None
        if hasattr(os, 'O_DIRECTORY'):
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
