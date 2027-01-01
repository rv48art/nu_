"""Stable candidate streaming data container. Passwords never enter argv."""
import os, struct, zlib, tempfile, pathlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from secure import keys, morph
MAGIC=b'HDS1'; CHUNK=1024*1024

def transform(src,dst,password=None,decode=False,poly=False):
    if password is not None and not password: raise ValueError('empty password')
    if poly and not password: raise ValueError('pattern requires password')
    dst=pathlib.Path(dst)
    if dst.exists(): raise FileExistsError(dst)
    fd,tmp=tempfile.mkstemp(dir=dst.parent)
    try:
        with os.fdopen(fd,'wb') as out, open(src,'rb') as f:
            if not decode:
                flags=int(password is not None)|2*int(poly)
                header=MAGIC+bytes([flags])+os.urandom(24); out.write(header)
            else:
                header=f.read(29)
                if len(header)!=29 or header[:4]!=MAGIC or header[4] not in (0,1,3): raise ValueError('header')
                flags=header[4]
                if bool(flags&1)!=bool(password is not None): raise ValueError('password mode mismatch')
            k=keys(password,header[5:21]) if flags&1 else None
            aes=AESGCM(k[:32]) if k else None
            for i in range(2**32):
                nonce=header[21:29]+struct.pack('>I',i)
                if not decode:
                    raw=f.read(CHUNK); c=zlib.compress(raw,6); mode=int(len(c)<len(raw)); payload=c if mode else raw
                    if flags&2: payload=morph(payload,k[32:]+nonce)
                    rec=struct.pack('>IIB',len(raw),len(payload)+(16 if aes else 0),mode)
                    out.write(rec); out.write(aes.encrypt(nonce,payload,header+rec+nonce) if aes else payload)
                    if not raw: break
                else:
                    rec=f.read(9)
                    if len(rec)!=9: raise ValueError('truncated record')
                    n,m,mode=struct.unpack('>IIB',rec)
                    if n>CHUNK or m>CHUNK+16 or mode>1: raise ValueError('record bounds')
                    payload=f.read(m)
                    if len(payload)!=m: raise ValueError('truncated payload')
                    if aes: payload=aes.decrypt(nonce,payload,header+rec+nonce)
                    if flags&2: payload=morph(payload,k[32:]+nonce,True)
                    if mode:
                        d=zlib.decompressobj(); payload=d.decompress(payload,n+1)
                        if not d.eof or d.unused_data or d.unconsumed_tail: raise ValueError('compression')
                    if len(payload)!=n: raise ValueError('size')
                    if not n:
                        if f.read(1): raise ValueError('trailing data')
                        break
                    out.write(payload)
            else: raise ValueError('record count')
            out.flush(); os.fsync(out.fileno())
        os.link(tmp,dst)
    finally: os.unlink(tmp)

if __name__=='__main__':
    import argparse,getpass
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['encode','decode']); p.add_argument('source'); p.add_argument('destination'); p.add_argument('--secure',action='store_true'); p.add_argument('--poly',action='store_true'); a=p.parse_args()
    transform(a.source,a.destination,getpass.getpass('Password: ') if a.secure or a.poly else None,a.action=='decode',a.poly)
