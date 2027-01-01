"""Rotate HPV1 archives without writing plaintext to disk."""
import argparse, getpass, os, secrets, stat, tempfile
from pathlib import Path
import vault, patternkey

def rotate(source, destination, old_key, new_key):
    if len(old_key)!=32 or len(new_key)!=32 or old_key==new_key:
        raise ValueError('distinct 256-bit keys required')
    dest=Path(destination)
    with open(source,'rb') as src:
        st=os.fstat(src.fileno())
        if not stat.S_ISREG(st.st_mode): raise ValueError('regular file required')
        h=vault.exact(src,vault.HEADER.size)
        magic,salt,size=vault.HEADER.unpack(h)
        if magic!=b'HPV1' or size>vault.MAX: raise ValueError('invalid header')
        if st.st_size!=vault.HEADER.size+size+16*(1+(size+vault.CHUNK-1)//vault.CHUNK): raise ValueError('invalid length')
        ns=secrets.token_bytes(16); nh=vault.HEADER.pack(magic,ns,size)
        a=vault.cipher(old_key,salt); b=vault.cipher(new_key,ns)
        fd,tmp=tempfile.mkstemp(prefix='.harurotate-',dir=dest.parent)
        try:
            with os.fdopen(fd,'w+b') as out:
                out.write(nh); remaining=size; i=0
                while remaining:
                    n=min(remaining,vault.CHUNK); nonce=i.to_bytes(12,'big')
                    plain=a.decrypt(nonce,vault.exact(src,n+16),h+nonce+b'D')
                    out.write(b.encrypt(nonce,plain,nh+nonce+b'D'))
                    remaining-=n; i+=1
                nonce=i.to_bytes(12,'big')
                a.decrypt(nonce,vault.exact(src,16),h+nonce+b'E')
                if src.read(1): raise ValueError('trailing data')
                out.write(b.encrypt(nonce,b'',nh+nonce+b'E'))
                out.flush(); os.fsync(out.fileno()); out.seek(0)
                if vault.exact(out,len(nh))!=nh: raise ValueError('verification failed')
                remaining=size; i=0
                while remaining:
                    n=min(remaining,vault.CHUNK); nonce=i.to_bytes(12,'big')
                    b.decrypt(nonce,vault.exact(out,n+16),nh+nonce+b'D'); remaining-=n; i+=1
                nonce=i.to_bytes(12,'big'); b.decrypt(nonce,vault.exact(out,16),nh+nonce+b'E')
                if out.read(1): raise ValueError('verification failed')
            os.link(tmp,dest)
        finally: os.unlink(tmp)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('old_credential','new_credential','source','destination'): p.add_argument(arg)
    args=p.parse_args()
    old=patternkey.unwrap(patternkey.load(args.old_credential),getpass.getpass('Old password: '))
    new=patternkey.unwrap(patternkey.load(args.new_credential),getpass.getpass('New password: '))
    rotate(args.source,args.destination,old,new)
if __name__=='__main__':
    try: main()
    except Exception as e: raise SystemExit('Rotation refused: '+type(e).__name__)
