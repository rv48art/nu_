"""Explicit TPM credential persistence in a trusted private state directory."""
import os, stat, hmac, secrets, fcntl, re
from recovery_records import parent_fd
from recovery_provider import TPMProvider, startup
NAME='recovery.tpm'

def provision(directory,key,provider=None):
    provider=TPMProvider() if provider is None else provider
    blob=provider.seal(key)
    if not isinstance(blob,bytes) or not 0<len(blob)<=65536: raise ValueError('invalid sealed blob')
    if not hmac.compare_digest(provider.unseal(blob),key): raise ValueError('verification failed')
    fd=parent_fd(directory)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
        temp='.recovery-tpm-'+secrets.token_hex(16)
        f=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            with os.fdopen(f,'wb') as out:
                out.write(blob); out.flush(); os.fsync(out.fileno())
            os.link(temp,NAME,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(temp,dir_fd=fd)
        os.fsync(fd)
    finally: os.close(fd)

class StoredTPMProvider:
    def __init__(self,directory,provider=None):
        self.directory=directory
        self.provider=TPMProvider() if provider is None else provider
    def load(self):
        fd=parent_fd(self.directory)
        try:
            f=os.open(NAME,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
            with os.fdopen(f,'rb') as inp:
                s=os.fstat(inp.fileno())
                if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or stat.S_IMODE(s.st_mode)!=0o600 or s.st_nlink!=1: raise PermissionError('unsafe sealed credential')
                blob=inp.read(65537)
                if not 0<len(blob)<=65536: raise ValueError('invalid sealed blob')
            key=self.provider.unseal(blob)
            if not isinstance(key,bytes) or len(key)!=32: raise ValueError('invalid secret')
            return key
        finally: os.close(fd)

def recover(state,parent,provider=None):
    if os.path.samefile(state,parent): raise ValueError('separate directories required')
    return startup(StoredTPMProvider(state,provider),parent)


def repair_publication(directory,provider=None):
    """Repair only a verified duplicate link; never promote orphan files."""
    provider=TPMProvider() if provider is None else provider
    fd=parent_fd(directory)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
        with os.fdopen(os.open(NAME,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd),'rb') as inp:
            st=os.fstat(inp.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)!=0o600: raise PermissionError('unsafe credential')
            if st.st_nlink==1: return False
            if st.st_nlink!=2: raise PermissionError('unexpected link count')
            matches=[]
            for name in os.listdir(fd):
                if not re.fullmatch(r'\.recovery-tpm-[0-9a-f]{32}',name): continue
                other=os.stat(name,dir_fd=fd,follow_symlinks=False)
                if (other.st_dev,other.st_ino)==(st.st_dev,st.st_ino): matches.append(name)
            if len(matches)!=1: raise PermissionError('unrecognised duplicate link')
            blob=inp.read(65537)
            if not 0<len(blob)<=65536: raise ValueError('invalid sealed blob')
            key=provider.unseal(blob)
            if not isinstance(key,bytes) or len(key)!=32: raise ValueError('invalid secret')
            os.unlink(matches[0],dir_fd=fd)
            os.fsync(fd)
            return True
    finally: os.close(fd)
