"""Streaming PatternKey file vault, HPV1. No in-place changes."""
import argparse, getpass, os, struct, tempfile, secrets, stat
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
import patternkey
CHUNK=1024*1024
HEADER=struct.Struct('>4s16sQ')
MAX=CHUNK*(2**32-1)
def cipher(key,salt):
    if len(key)!=32: raise ValueError('invalid key')
    return AESGCM(HKDF(algorithm=hashes.SHA256(),length=32,salt=salt,info=b'HaruDots HPV1').derive(key))
def exact(f,n):
    b=f.read(n)
    if len(b)!=n: raise ValueError('truncated vault')
    return b
def transform(source,destination,key,decrypt=False,*,guard=None):
    if guard: guard()
    dest=Path(destination)
    with open(source,'rb') as src:
        st=os.fstat(src.fileno())
        if not stat.S_ISREG(st.st_mode): raise ValueError('regular file required')
        if decrypt:
            header=exact(src,HEADER.size); magic,salt,size=HEADER.unpack(header)
            if magic!=b'HPV1' or size>MAX: raise ValueError('invalid header')
            if st.st_size!=HEADER.size+size+16*(1+(size+CHUNK-1)//CHUNK): raise ValueError('invalid length')
        else:
            size=st.st_size
            if size>MAX: raise ValueError('file too large')
            salt=secrets.token_bytes(16); header=HEADER.pack(b'HPV1',salt,size)
        a=cipher(key,salt)
        fd,tmp=tempfile.mkstemp(prefix='.haruvault-',dir=dest.parent)
        try:
            with os.fdopen(fd,'wb') as out:
                if not decrypt: out.write(header)
                remaining=size; i=0
                while remaining:
                    if guard: guard()
                    n=min(CHUNK,remaining); nonce=i.to_bytes(12,'big'); aad=header+nonce+b'D'
                    if decrypt: out.write(a.decrypt(nonce,exact(src,n+16),aad))
                    else: out.write(a.encrypt(nonce,exact(src,n),aad))
                    remaining-=n; i+=1
                nonce=i.to_bytes(12,'big'); aad=header+nonce+b'E'
                if decrypt: a.decrypt(nonce,exact(src,16),aad)
                else: out.write(a.encrypt(nonce,b'',aad))
                if src.read(1): raise ValueError('unexpected trailing data')
                out.flush(); os.fsync(out.fileno())
            if guard: guard()
            os.link(tmp,dest) # atomic no-overwrite publication
        finally: os.unlink(tmp)
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('action',choices=['seal','unlock']); p.add_argument('credential'); p.add_argument('source'); p.add_argument('destination'); a=p.parse_args()
    key=patternkey.unwrap(patternkey.load(a.credential),getpass.getpass('Credential password: '))
    transform(a.source,a.destination,key,a.action=='unlock')
if __name__=='__main__':
    try: main()
    except Exception as e: raise SystemExit('Vault refused: '+type(e).__name__)


def seal_writer(destination,key,size,producer,*,guard=None):
    """Encrypt a bounded producer stream directly into the existing HPV1 format."""
    if not 0<=size<=MAX: raise ValueError('invalid size')
    if guard: guard()
    salt=secrets.token_bytes(16); header=HEADER.pack(b'HPV1',salt,size); a=cipher(key,salt)
    dest=Path(destination); fd,tmp=tempfile.mkstemp(prefix='.haruvault-',dir=dest.parent)
    try:
        with os.fdopen(fd,'wb') as out:
            out.write(header)
            class Writer:
                def __init__(self): self.buf=bytearray(); self.count=0; self.i=0
                def emit(self):
                    if guard: guard()
                    nonce=self.i.to_bytes(12,'big'); out.write(a.encrypt(nonce,bytes(self.buf),header+nonce+b'D')); self.i+=1; self.buf.clear()
                def write(self,data):
                    if self.count+len(data)>size: raise ValueError('producer overflow')
                    self.count+=len(data); view=memoryview(data)
                    while view:
                        n=min(len(view),CHUNK-len(self.buf)); self.buf.extend(view[:n]); view=view[n:]
                        if len(self.buf)==CHUNK: self.emit()
                    return len(data)
            w=Writer(); producer(w)
            if w.count!=size: raise ValueError('producer length mismatch')
            if w.buf: w.emit()
            nonce=w.i.to_bytes(12,'big'); out.write(a.encrypt(nonce,b'',header+nonce+b'E')); out.flush(); os.fsync(out.fileno())
        if guard: guard()
        os.link(tmp,dest)
    finally: os.unlink(tmp)

class PlainReader:
    """Authenticated bounded HPV1 reader; finish must precede publication."""
    def __init__(self,src,key,guard=None):
        self.src,self.guard=src,guard
        st=os.fstat(src.fileno()); self.header=exact(src,HEADER.size)
        magic,salt,self.remaining=HEADER.unpack(self.header)
        if not stat.S_ISREG(st.st_mode) or magic!=b'HPV1' or self.remaining>MAX or st.st_size!=HEADER.size+self.remaining+16*(1+(self.remaining+CHUNK-1)//CHUNK): raise ValueError('invalid vault')
        self.a=cipher(key,salt); self.i=0; self.buf=b''; self.done=False
    def read(self,n):
        if not 0<=n<=CHUNK: raise ValueError('invalid read size')
        out=bytearray()
        while len(out)<n:
            if not self.buf:
                if not self.remaining: break
                if self.guard: self.guard()
                size=min(CHUNK,self.remaining); nonce=self.i.to_bytes(12,'big')
                self.buf=self.a.decrypt(nonce,exact(self.src,size+16),self.header+nonce+b'D'); self.remaining-=size; self.i+=1
            take=min(n-len(out),len(self.buf)); out.extend(self.buf[:take]); self.buf=self.buf[take:]
        return bytes(out)
    def finish(self):
        if self.done: return
        while self.read(CHUNK): pass
        if self.guard: self.guard()
        nonce=self.i.to_bytes(12,'big'); self.a.decrypt(nonce,exact(self.src,16),self.header+nonce+b'E')
        if self.src.read(1): raise ValueError('trailing data')
        self.done=True
