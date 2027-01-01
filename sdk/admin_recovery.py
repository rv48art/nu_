"""Password-wrapped administrator backup, distinct from vault credentials."""
import os, secrets, stat
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from patternkey import derive, write_new
MAGIC=b'HAR1'
def backup(secret,password,path):
    if not isinstance(secret,bytes) or len(secret)!=32 or len(password)<12: raise ValueError('invalid secret or password')
    salt=secrets.token_bytes(16); nonce=secrets.token_bytes(12); header=MAGIC+salt+nonce
    write_new(path,header+AESGCM(derive(password,salt)).encrypt(nonce,secret,header))
def recover(path,password):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077: raise ValueError('unsafe backup')
        b=f.read(81)
    if len(b)!=80 or b[:4]!=MAGIC: raise ValueError('invalid administrator backup')
    return AESGCM(derive(password,b[4:20])).decrypt(b[20:32],b[32:],b[:32])
