"""Authenticated local policy snapshots; separate administrator secret required."""
import os, json, stat, tempfile, re, hmac
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from credentials import Registry
MAGIC=b'HCR1'; LIMIT=1024*1024

def _cipher(secret):
    if not isinstance(secret,bytes) or len(secret)!=32: raise ValueError('32-byte administrator secret required')
    return AESGCM(secret)

def save(registry,path,secret):
    path=Path(path)
    data=json.dumps({'check':registry._check,'entries':registry.entries},sort_keys=True,separators=(',',':')).encode()
    if len(data)>LIMIT: raise ValueError('registry too large')
    nonce=os.urandom(12); blob=MAGIC+nonce+_cipher(secret).encrypt(nonce,data,MAGIC)
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(blob); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def load(path,secret,vault_key):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077: raise ValueError('unsafe registry file')
        blob=f.read(LIMIT+33)
    if len(blob)>LIMIT+32 or len(blob)<32 or blob[:4]!=MAGIC: raise ValueError('invalid registry')
    obj=json.loads(_cipher(secret).decrypt(blob[4:16],blob[16:],MAGIC))
    r=Registry(vault_key)
    if not hmac.compare_digest(r._check,obj['check']): raise ValueError('different vault')
    entries=obj['entries']
    if not isinstance(entries,dict) or any(not re.fullmatch('[0-9a-f]{64}',k) or v not in ('active','revoked') for k,v in entries.items()): raise ValueError('invalid entries')
    r.entries=entries
    return r
