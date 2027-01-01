"""Create independently password-wrapped recovery credentials without changing vault keys."""
import argparse, getpass, os, tempfile
from pathlib import Path
import patternkey

def rewrap(source, destination, old_password, new_password):
    if len(new_password)<12 or new_password==old_password:
        raise ValueError('Use a different password of at least 12 characters')
    key=patternkey.unwrap(patternkey.load(source),old_password)
    blob=patternkey.wrap(key,new_password)
    dest=Path(destination)
    with tempfile.TemporaryDirectory(prefix='.recovery-',dir=dest.parent) as tmp:
        candidate=Path(tmp)/('key.png' if dest.suffix.lower()=='.png' else 'key.hpk')
        if candidate.suffix=='.png': patternkey.image_key(blob,candidate)
        else: patternkey.write_new(candidate,blob)
        os.chmod(candidate,0o600)
        if patternkey.unwrap(patternkey.load(candidate),new_password)!=key:
            raise ValueError('Recovery verification failed')
        with candidate.open('rb') as f: os.fsync(f.fileno())
        os.link(candidate,dest)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('source'); p.add_argument('destination'); a=p.parse_args()
    old=getpass.getpass('Existing password: '); new=getpass.getpass('New password: ')
    if new!=getpass.getpass('Confirm: '): raise ValueError('Passwords differ')
    rewrap(a.source,a.destination,old,new)
if __name__=='__main__':
    try: main()
    except Exception as e: raise SystemExit('Recovery refused: '+type(e).__name__)
