"""Provision encrypted systemd user credentials without plaintext source files."""
import os, subprocess, tempfile, stat, getpass
from pathlib import Path
NAMES={'vault-password','administrator-secret'}
def provision(directory,name,secret):
    if name not in NAMES or not isinstance(secret,bytes) or not secret or len(secret)>4096 or (name=='administrator-secret' and len(secret)!=32):
        raise ValueError('invalid credential')
    directory=Path(directory)
    s=directory.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077: raise PermissionError('unsafe directory')
    result=subprocess.run(['systemd-creds','--user','--with-key=host','--name='+name,'encrypt','-','-'],input=secret,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=30)
    if not result.stdout or len(result.stdout)>65536: raise ValueError('invalid encrypted output')
    fd,temp=tempfile.mkstemp(dir=directory)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(result.stdout); f.flush(); os.fsync(f.fileno())
        os.link(temp,directory/(name+'.cred'))
    finally: os.unlink(temp)
    fd=os.open(directory,os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('directory'); p.add_argument('name',choices=sorted(NAMES)); a=p.parse_args()
    value=getpass.getpass('Credential (administrator secret as 64 hex digits): ')
    provision(a.directory,a.name,bytes.fromhex(value) if a.name=='administrator-secret' else value.encode())
