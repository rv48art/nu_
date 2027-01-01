"""Lossless multimedia archive with optional bytewise delta transform."""
import argparse, getpass, pathlib
import secure
MAGIC=b'HDM1'
def encode(data,password=None,poly=False):
    if len(data)>secure.MAX-9: raise ValueError('media too large')
    raw=MAGIC+b'\0'+data
    best=secure.pack(raw)
    # Bytewise delta is reversible for any file; select only when beneficial.
    delta=bytes((v-(data[i-1] if i else 0))%256 for i,v in enumerate(data))
    alt=MAGIC+b'\1'+delta
    if len(secure.pack(alt))<len(best): raw=alt
    return secure.pack(raw,password=password,poly=poly)
def decode(blob,password=None,require_secure=False):
    kind,raw=secure.unpack(blob,password,require_secure)
    if kind!=0 or len(raw)<5 or raw[:4]!=MAGIC: raise ValueError('media header')
    mode=raw[4]; data=raw[5:]
    if mode==0:return data
    if mode!=1:raise ValueError('media mode')
    out=bytearray(); prev=0
    for v in data:
        prev=(prev+v)%256; out.append(prev)
    return bytes(out)
def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['encode','decode']); p.add_argument('source'); p.add_argument('destination'); p.add_argument('--secure',action='store_true'); p.add_argument('--poly',action='store_true'); a=p.parse_args()
    if a.poly and not a.secure:p.error('--poly requires --secure')
    with open(a.source,'rb') as f:data=f.read(secure.MAX+55)
    if len(data)>secure.MAX+54:raise ValueError('input too large')
    pw=getpass.getpass() if a.secure else None
    result=encode(data,pw,a.poly) if a.action=='encode' else decode(data,pw,a.secure)
    with open(a.destination,'xb') as f:f.write(result)
if __name__=='__main__':main()
