"""Explicit local recovery startup; no automatic deletion outside the supplied parent."""
import os, stat, argparse, json
from recovery_records import parent_fd, cleanup
NAME='recovery.secret'

def secret(directory, *, initialize=False):
    fd=parent_fd(directory)
    try:
        if initialize:
            key=os.urandom(32)
            f=os.open(NAME,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
            with os.fdopen(f,'wb') as out:
                out.write(key); out.flush(); os.fsync(out.fileno())
            os.fsync(fd)
        f=os.open(NAME,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        with os.fdopen(f,'rb') as inp:
            s=os.fstat(inp.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or stat.S_IMODE(s.st_mode)!=0o600 or s.st_nlink!=1:
                raise PermissionError('unsafe recovery secret')
            key=inp.read(33)
            if len(key)!=32: raise ValueError('invalid recovery secret length')
            return key
    finally: os.close(fd)

def startup(state, parent):
    if os.path.samefile(state,parent): raise ValueError('separate state and recovery directories required')
    return cleanup(parent,secret(state))

def main():
    p=argparse.ArgumentParser(); p.add_argument('state'); p.add_argument('--initialize',action='store_true'); p.add_argument('--parent'); a=p.parse_args()
    if a.initialize:
        if a.parent: p.error('initialize separately from cleanup')
        secret(a.state,initialize=True)
    else:
        if not a.parent: p.error('--parent required')
        print(json.dumps(startup(a.state,a.parent)))
if __name__=='__main__': main()
