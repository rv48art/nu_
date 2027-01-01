"""Local publisher policy. Registry is trusted local configuration, not remote input."""
import hashlib, json, pathlib, subprocess
import trust

class Publishers:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.entries = json.loads(self.path.read_text()) if self.path.exists() else {}
        if not isinstance(self.entries, dict): raise ValueError('invalid registry')
    def add(self, public, name):
        if len(public)!=32 or not isinstance(name,str) or not name.strip(): raise ValueError('invalid publisher')
        ident=hashlib.sha256(public).hexdigest()
        if ident in self.entries: raise ValueError('publisher already registered')
        self.entries[ident]={'public':public.hex(),'name':name,'revoked':False}
        return ident
    def revoke(self, ident):
        self.entries[ident]['revoked']=True
    def save(self):
        import tempfile, os
        with tempfile.NamedTemporaryFile(mode='w',dir=self.path.parent,delete=False) as f:
            tmp=f.name
            try:
                json.dump(self.entries,f,sort_keys=True); f.flush(); os.fsync(f.fileno())
                os.replace(tmp,self.path)
            finally:
                if os.path.exists(tmp): os.unlink(tmp)
    def public(self, ident):
        e=self.entries[ident]
        if e['revoked'] is not False: raise ValueError('revoked publisher')
        p=bytes.fromhex(e['public'])
        if len(p)!=32 or hashlib.sha256(p).hexdigest()!=ident: raise ValueError('invalid publisher identity')
        return p
    def verify(self, ident, kind, payload, signature):
        trust.verify(self.public(ident),kind,payload,signature)
    def execute(self, ident, payload, signature, native, password=None):
        import tempfile
        self.verify(ident,'executable',payload,signature)
        with tempfile.TemporaryDirectory() as d:
            p,s,b=[pathlib.Path(d)/x for x in ('pub','sig','program')]
            p.write_bytes(self.public(ident)); s.write_bytes(signature); b.write_bytes(payload)
            return subprocess.run([str(pathlib.Path(native).resolve()),'--trusted' if password is None else '--trusted-secure',str(p),str(s),str(b)],input=b'' if password is None else password,capture_output=True,timeout=15)
