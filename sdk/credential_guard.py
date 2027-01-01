"""POSIX serialized policy updates with externally pinned snapshot digest."""
import os, stat, hashlib, hmac
from contextlib import contextmanager
from pathlib import Path
from credential_store import load, save, LIMIT

@contextmanager
def locked(path):
    if os.name != 'posix':
        raise NotImplementedError('Credential locking requires POSIX file locks')
    import fcntl
    p=Path(path)
    fd=os.open(str(p)+'.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077: raise ValueError('unsafe lock')
        fcntl.flock(fd,fcntl.LOCK_EX)
        yield
    finally: os.close(fd)

def digest(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077: raise ValueError('unsafe snapshot')
        b=f.read(LIMIT+33)
    if len(b)>LIMIT+32: raise ValueError('oversized snapshot')
    return hashlib.sha256(b).hexdigest()

def checked(path,secret,key,expected):
    if not isinstance(expected,str) or not hmac.compare_digest(digest(path),expected): raise ValueError('snapshot mismatch')
    return load(path,secret,key)

def read(path,secret,key,expected):
    with locked(path): return checked(path,secret,key,expected)

def update(path,secret,key,expected,mutate):
    with locked(path):
        r=checked(path,secret,key,expected)
        before=dict(r.entries)
        mutate(r)
        if any(r.entries.get(k) not in ('active','revoked') or (v=='revoked' and r.entries[k]!='revoked') for k,v in before.items()): raise ValueError('invalid transition')
        if 'active' not in r.entries.values(): raise ValueError('no active credential')
        save(r,path,secret)
        fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
        return digest(path)
