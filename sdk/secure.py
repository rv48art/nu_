"""Versioned authenticated containers, optional keyed per-block permutation."""
import os,struct,zlib,hmac
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
MAX=16*1024*1024

def keys(password,salt):
    root=Scrypt(salt=salt,length=32,n=2**15,r=8,p=1).derive(password.encode())
    return HKDF(algorithm=hashes.SHA256(),length=64,salt=salt,info=b'HaruDots3 keys').derive(root)

def morph(data,key,reverse=False):
    out=bytearray()
    for i in range(0,len(data),4096):
        prefix=struct.pack('<Q',i//4096)
        table=bytes(sorted(range(256),key=lambda x:hmac.digest(key,prefix+bytes([x]),'sha256')))
        if reverse: table=bytes(sorted(range(256),key=table.__getitem__))
        out.extend(data[i:i+4096].translate(table))
    return bytes(out)

def pack(data,kind=0,password=None,poly=False):
    if len(data)>MAX or kind not in (0,1) or (poly and not password): raise ValueError('invalid input')
    if password is not None and not password: raise ValueError('empty password')
    c=zlib.compress(data,9); compressed=len(c)<len(data); payload=c if compressed else data
    flags=int(compressed)|(2 if password is not None else 0)|(4 if poly else 0)
    header=b'HDD3'+bytes([kind,flags])+struct.pack('<I',len(data))
    if password is not None:
        salt=os.urandom(16); nonce=os.urandom(12); header+=salt+nonce; k=keys(password,salt)
        if poly: payload=morph(payload,k[32:])
        payload=AESGCM(k[:32]).encrypt(nonce,payload,header)
    return header+payload

def unpack(blob,password=None,require_secure=False):
    if len(blob)<10 or len(blob)>MAX+54 or blob[:4]!=b'HDD3': raise ValueError('container')
    kind,flags=blob[4:6]; size=struct.unpack_from('<I',blob,6)[0]
    if kind not in (0,1) or flags>7 or size>MAX or (flags&4 and not flags&2): raise ValueError('header')
    if require_secure and not flags&2: raise ValueError('encryption required')
    if flags&2:
        if not password or len(blob)<54: raise ValueError('password required')
        k=keys(password,blob[10:26]); data=AESGCM(k[:32]).decrypt(blob[26:38],blob[38:],blob[:38])
        if flags&4: data=morph(data,k[32:],True)
    else: data=blob[10:]
    if flags&1:
        d=zlib.decompressobj(); data=d.decompress(data,size+1)
        if not d.eof or d.unused_data or d.unconsumed_tail: raise ValueError('compressed stream')
    if len(data)!=size: raise ValueError('length')
    return kind,data
