"""Password-wrapped recovery secret, separate from legacy plaintext storage."""
import os, stat
from recovery_records import parent_fd, cleanup
from patternkey import wrap, unwrap
NAME='recovery.wrapped'

def secret(directory,password,*,initialize=False):
    if not isinstance(password,str) or len(password)<12:
        raise ValueError('password must contain at least 12 characters')
    fd=parent_fd(directory)
    try:
        if initialize:
            blob=wrap(os.urandom(32),password)
            f=os.open(NAME,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
            with os.fdopen(f,'wb') as out:
                out.write(blob); out.flush(); os.fsync(out.fileno())
            os.fsync(fd)
        f=os.open(NAME,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        with os.fdopen(f,'rb') as inp:
            s=os.fstat(inp.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or stat.S_IMODE(s.st_mode)!=0o600 or s.st_nlink!=1:
                raise PermissionError('unsafe wrapped secret')
            blob=inp.read(1025)
            if len(blob)>1024: raise ValueError('oversized secret')
            return unwrap(blob,password)
    finally: os.close(fd)

def startup(state,parent,password):
    if os.path.samefile(state,parent): raise ValueError('separate directories required')
    return cleanup(parent,secret(state,password))
