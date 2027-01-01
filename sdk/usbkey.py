"""Non-destructive LUKS2 USB credential provisioning. Never formats a device."""
import argparse, json, os, subprocess, shutil, getpass, secrets
from pathlib import Path
from patternkey import wrap, write_new

def run(args): return subprocess.run(args,check=True,text=True,capture_output=True).stdout

def verify_mount(mount):
    p=Path(mount).resolve(strict=True)
    if not p.is_dir() or not os.path.ismount(p): raise ValueError('Specify an existing mounted volume root')
    info=json.loads(run(['findmnt','--json','--mountpoint',str(p),'--output','SOURCE,TARGET']))['filesystems']
    if len(info)!=1 or Path(info[0]['target']).resolve()!=p: raise ValueError('Mount mismatch')
    source=info[0]['source'].split('[',1)[0]
    if not source.startswith('/dev/'): raise ValueError('Not a local block device')
    devices=json.loads(run(['lsblk','--json','--inverse','--paths','--output','NAME,TYPE,FSTYPE,TRAN',source]))['blockdevices']
    def walk(nodes):
        for n in nodes:
            yield n
            yield from walk(n.get('children',[]))
    chain=list(walk(devices))
    if not any(n['type']=='crypt' for n in chain) or not any(n.get('fstype')=='crypto_LUKS' for n in chain): raise ValueError('LUKS encrypted mount required')
    if not any(n.get('tran')=='usb' for n in chain): raise ValueError('USB transport not verified')
    return p

def provision(mount,password):
    p=verify_mount(mount)
    if len(password)<12: raise ValueError('Use at least 12 characters for the credential password')
    dest=p/'personal.hkey'; write_new(dest,wrap(secrets.token_bytes(32),password)); return dest

def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('mount'); parser.add_argument('--provision',action='store_true'); a=parser.parse_args()
    p=verify_mount(a.mount)
    if not a.provision: print('Encrypted USB mount verified:',p); return
    pw=getpass.getpass('Independent PatternKey password: ')
    if pw!=getpass.getpass('Confirm: '): raise ValueError('Passwords differ')
    print('Credential created:',provision(p,pw))
if __name__=='__main__':
    try: main()
    except Exception as e: raise SystemExit('Refused: '+str(e))
