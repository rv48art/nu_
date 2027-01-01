"""Persistent deny-by-default grants in a trusted, private administrator directory."""
import os, stat, json, tempfile, fcntl, hashlib, hmac
from pathlib import Path
from dataclasses import asdict
from bridge_permissions import Bridge, Grant
from bridge_ipc import unique

class PersistentBridge:
    def __init__(self, operate, directory, *, trusted_digest=None):
        self.operate=operate
        self.directory=Path(directory)
        self.trusted_digest=trusted_digest
    def _transaction(self, action):
        fd=os.open(self.directory,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY)
        try:
            s=os.fstat(fd)
            if s.st_uid!=os.getuid() or stat.S_IMODE(s.st_mode)!=0o700: raise PermissionError('private directory required')
            fcntl.flock(fd,fcntl.LOCK_EX)
            return action(fd)
        finally: os.close(fd)
    def _read(self,fd):
        f=os.open('grants.json',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        with os.fdopen(f,'rb') as inp:
            s=os.fstat(inp.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or stat.S_IMODE(s.st_mode)!=0o600 or s.st_nlink!=1: raise PermissionError('unsafe policy')
            data=inp.read(1048577)
        if len(data)>1048576: raise ValueError('policy too large')
        if self.trusted_digest is not None:
            expected=self.trusted_digest()
            if not isinstance(expected,bytes) or len(expected)!=32 or not hmac.compare_digest(hashlib.sha256(data).digest(),expected):
                raise PermissionError("policy digest mismatch")
        rows=json.loads(data,object_pairs_hook=unique)
        if type(rows) is not list: raise ValueError('invalid policy')
        return frozenset(Grant(**r) for r in rows)
    def _write(self,fd,grants):
        if self.trusted_digest is not None: raise PermissionError("verified policy is read-only; administrator must publish and anchor separately")
        import secrets
        data=json.dumps([asdict(g) for g in sorted(grants,key=repr)]).encode()
        if len(data)>1048576: raise ValueError('policy too large')
        name='.policy-'+secrets.token_hex(16)
        f=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600,dir_fd=fd)
        try:
            with os.fdopen(f,'wb') as out:
                out.write(data); out.flush(); os.fsync(out.fileno())
            os.replace(name,'grants.json',src_dir_fd=fd,dst_dir_fd=fd)
            os.fsync(fd)
        finally:
            try: os.unlink(name,dir_fd=fd)
            except FileNotFoundError: pass
    def initialize(self,grants):
        grants=frozenset(grants)
        if not all(isinstance(g,Grant) for g in grants): raise ValueError('invalid grants')
        def action(fd):
            try: os.stat('grants.json',dir_fd=fd,follow_symlinks=False)
            except FileNotFoundError: self._write(fd,grants)
            else: raise FileExistsError('policy exists')
        self._transaction(action)
    def revoke(self,grant):
        if not isinstance(grant,Grant): raise ValueError('invalid grant')
        self._transaction(lambda fd:self._write(fd,self._read(fd)-{grant}))
    def revoke_all(self):
        self._transaction(lambda fd:self._write(fd,frozenset()))
    def dispatch(self,request):
        return self._transaction(lambda fd:Bridge(self.operate,self._read(fd)).dispatch(request))
