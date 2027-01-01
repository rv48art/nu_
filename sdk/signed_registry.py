"""Signed registry snapshots with local monotonic state. Single writer only."""
import hashlib,json,os,tempfile,pathlib,stat
from contextlib import contextmanager

@contextmanager
def writer_lock(path):
    import fcntl
    fd=os.open(str(path)+".lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.geteuid() or st.st_mode & 0o077: raise ValueError("unsafe registry lock")
        fcntl.flock(fd,fcntl.LOCK_EX)
        yield
    finally: os.close(fd)
import dictionary,trust,publishers

def validate(obj):
    if not isinstance(obj,dict) or set(obj)!={'sequence','entries'} or type(obj['sequence']) is not int or not 1<=obj['sequence']<2**63 or not isinstance(obj['entries'],dict): raise ValueError('snapshot schema')
    for ident,e in obj['entries'].items():
        if not isinstance(e,dict) or set(e)!={'public','name','revoked'} or not isinstance(e['name'],str) or not e['name'].strip() or type(e['revoked']) is not bool: raise ValueError('entry schema')
        p=bytes.fromhex(e['public'])
        if len(p)!=32 or hashlib.sha256(p).hexdigest()!=ident: raise ValueError('identity')
    return obj

def payload(obj): return b'HaruDots-registry-v1\0'+dictionary.canonical(validate(obj))
def sign(key,obj): return trust.sign(key,'release',payload(obj))

class Registry:
    def __init__(self,path,root):
        self.path=pathlib.Path(path); self.root=root
    def read(self):
        fd=os.open(self.path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as f:
            st=os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.geteuid() or st.st_mode & 0o077: raise ValueError('unsafe registry file')
            data=f.read(4*1024*1024+1)
            if len(data)>4*1024*1024: raise ValueError('registry too large')
        envelope=json.loads(data); obj=envelope['snapshot']; trust.verify(self.root,'release',payload(obj),bytes.fromhex(envelope['signature'])); return obj
    def accept(self,obj,signature):
        trust.verify(self.root,'release',payload(obj),signature)
        if len(json.dumps({'snapshot':obj,'signature':signature.hex()},sort_keys=True).encode())>4*1024*1024: raise ValueError('registry too large')
        with writer_lock(self.path):
            self._accept_locked(obj,signature)
    def _accept_locked(self,obj,signature):
        if os.path.lexists(self.path):
            old=self.read()
            if obj['sequence']<=old['sequence']: raise ValueError('rollback')
            for ident,e in old['entries'].items():
                if ident not in obj['entries'] or (e['revoked'] and not obj['entries'][ident]['revoked']): raise ValueError('identity removal or revocation reversal')
        with tempfile.NamedTemporaryFile(mode='w',dir=self.path.parent,delete=False) as f:
            tmp=f.name
            try:
                json.dump({'snapshot':obj,'signature':signature.hex()},f,sort_keys=True); f.flush(); os.fsync(f.fileno()); os.replace(tmp,self.path)
            finally:
                if os.path.exists(tmp): os.unlink(tmp)
    def policy(self):
        p=publishers.Publishers.__new__(publishers.Publishers); p.entries=self.read()['entries']; return p
    def execute(self,*args,**kwargs): return self.policy().execute(*args,**kwargs)
