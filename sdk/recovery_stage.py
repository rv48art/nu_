"""Private staging with explicit orphan cleanup under a trusted parent."""
import os, stat, tempfile, fcntl, shutil
from pathlib import Path
from contextlib import contextmanager
PREFIX='.harudots-recovery-'
@contextmanager
def staging(parent):
    # Hold a parent-directory advisory lock throughout creation and use.
    fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(prefix=PREFIX,dir=parent) as tmp:
            yield tmp
    finally: os.close(fd)

def cleanup(parent):
    """Explicit cleanup; only use in a dedicated trusted recovery directory."""
    fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    removed=[]
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for name in os.listdir(fd):
            if not name.startswith(PREFIX): continue
            st=os.stat(name,dir_fd=fd,follow_symlinks=False)
            if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)!=0o700: continue
            if not shutil.rmtree.avoids_symlink_attacks: raise RuntimeError('safe cleanup unavailable')
            shutil.rmtree(name,dir_fd=fd)
            removed.append(name)
        os.fsync(fd)
        return removed
    finally: os.close(fd)
