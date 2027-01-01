"""Administrator-managed durable digest reference; not hardware rollback resistant."""
import os, stat, fcntl, secrets, hmac
from recovery_records import parent_fd

class TrustReference:
    def __init__(self, directory): self.directory=directory
    def _read(self, fd):
        f=os.open('policy.sha256',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        with os.fdopen(f,'rb') as stream:
            s=os.fstat(stream.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or stat.S_IMODE(s.st_mode)!=0o600 or s.st_nlink!=1: raise PermissionError('unsafe trust reference')
            data=stream.read(33)
        if len(data)!=32: raise ValueError('invalid reference')
        return data
    def __call__(self):
        fd=parent_fd(self.directory)
        try: return self._read(fd)
        finally: os.close(fd)
    def publish(self, digest, *, previous=None):
        if type(digest) is not bytes or len(digest)!=32: raise ValueError('invalid digest')
        if previous is not None and (type(previous) is not bytes or len(previous)!=32): raise ValueError('invalid previous digest')
        fd=parent_fd(self.directory)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX)
            if previous is None:
                try: os.stat('policy.sha256',dir_fd=fd,follow_symlinks=False)
                except FileNotFoundError: pass
                else: raise FileExistsError('reference exists')
            elif not hmac.compare_digest(self._read(fd),previous): raise PermissionError('stale reference')
            name='.anchor-'+secrets.token_hex(16)
            f=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
            try:
                with os.fdopen(f,'wb') as stream:
                    stream.write(digest); stream.flush(); os.fsync(stream.fileno())
                os.replace(name,'policy.sha256',src_dir_fd=fd,dst_dir_fd=fd)
                os.fsync(fd)
            finally:
                try: os.unlink(name,dir_fd=fd)
                except FileNotFoundError: pass
        finally: os.close(fd)
