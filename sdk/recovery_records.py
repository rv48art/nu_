"""Authenticated orphan cleanup for a dedicated private Linux directory."""
import os, stat, hmac, hashlib, shutil, fcntl, tempfile
from contextlib import contextmanager
from recovery_stage import PREFIX
class RecoveryCancelled(RuntimeError): pass
MARKER='.harudots-record'
def token(key, name, st, parent):
    if not isinstance(key,bytes) or len(key)!=32: raise ValueError('32-byte recovery secret required')
    return hmac.digest(key, f'HDR1:{parent.st_dev}:{parent.st_ino}:{name}:{st.st_dev}:{st.st_ino}'.encode(), 'sha256')
def parent_fd(parent):
    fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    st=os.fstat(fd)
    if st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)!=0o700:
        os.close(fd); raise PermissionError('private owned parent required')
    return fd
@contextmanager
def staging(parent,key):
    fd=parent_fd(parent)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(prefix=PREFIX,dir=parent) as tmp:
            name=os.path.basename(tmp)
            d=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            try:
                value=token(key,name,os.fstat(d),os.fstat(fd))
                m=os.open(MARKER,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=d)
                with os.fdopen(m,'wb') as f: f.write(value); f.flush(); os.fsync(f.fileno())
                os.fsync(d); os.fsync(fd)
                yield tmp
            finally: os.close(d)
    finally: os.close(fd)
def cleanup(parent,key,*,checkpoint=None):
    fd=parent_fd(parent); removed=[]
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for name in os.listdir(fd):
            if checkpoint is not None: checkpoint()
            if not name.startswith(PREFIX): continue
            try:
                d=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
                try:
                    st=os.fstat(d)
                    if st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)!=0o700: continue
                    m=os.open(MARKER,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=d)
                    with os.fdopen(m,'rb') as f:
                        ms=os.fstat(f.fileno())
                        if not stat.S_ISREG(ms.st_mode) or ms.st_uid!=os.getuid() or stat.S_IMODE(ms.st_mode)!=0o600: continue
                        valid=hmac.compare_digest(f.read(33),token(key,name,st,os.fstat(fd)))
                    if not valid: continue
                    now=os.stat(name,dir_fd=fd,follow_symlinks=False)
                    if (now.st_dev,now.st_ino)!=(st.st_dev,st.st_ino): continue
                    if not shutil.rmtree.avoids_symlink_attacks: raise RuntimeError('safe cleanup unavailable')
                    if checkpoint is not None:
                        try: checkpoint()
                        except Exception as exc: raise RecoveryCancelled("recovery cancelled") from exc
                    shutil.rmtree(name,dir_fd=fd); removed.append(name)
                finally: os.close(d)
            except OSError: continue
        return removed
    finally:
        try: os.fsync(fd)
        finally: os.close(fd)
