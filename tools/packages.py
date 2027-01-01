"""Resolve and stage an offline Debian package pool from signed indexes."""
from pathlib import Path
from debian.debian_support import Version
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import re, json, os, sys, lzma, subprocess

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
D=Path('.work/downloads')
DEST=Path('.work/debs')
DEST.mkdir(parents=True,exist_ok=True)
BASE='https://deb.debian.org/debian/'
SEC='https://deb.debian.org/debian-security/'
installed={k.split(':')[0]:v for k,v in (x.split()[:2] for x in Path('.work/boot/live/filesystem.packages').read_text().splitlines() if x.strip())}
packages={}
virtual=set()
for name, release, mirror in [('trixie.main','deb',BASE),('trixie.sec.main','trixie.sec',SEC)]:
    data=(D/name).read_bytes()
    if not re.search(r'^ '+sha256(data).hexdigest()+r' +'+str(len(data))+r' main/binary-amd64/Packages.xz$',(D/release).read_text('utf8'),re.M):
        raise SystemExit('Invalid index '+name)
    for doc in lzma.decompress(data).decode().split('\n\n'):
        f=dict(x.split(': ',1) for x in doc.splitlines() if ': ' in x and not x.startswith(' ') and x.split(': ',1)[0] in ('Package','Depends','Pre-Depends','SHA256','Size','Version','Filename','Provides','Architecture'))
        if 'Package' not in f:continue
        k=f['Package']
        if k not in packages or Version(packages[k]['Version']) < Version(f['Version']):
            packages[k]=dict(f,mirror=mirror)
        if k in installed:
            virtual.update(a.strip().split()[0].split(':')[0] for a in f.get('Provides','').split(',') if a.strip())

extra=Path('build/packages.txt').read_text().split()
updates=[k for k in installed if k in packages and Version(installed[k]) < Version(packages[k]['Version'])]
print('Updates',len(updates),[k for k in updates if 'l10n-' not in k])
print('Outside main', ' '.join(k for k in installed if k not in packages))
todo=list(extra+updates)
chosen={}
while todo:
    k=todo.pop()
    if k in chosen or (k in installed and k not in updates):continue
    if k not in packages:
        print('MISSING',k);continue
    f=packages[k]
    chosen[k]=f
    for expr in (f.get('Depends','')+','+f.get('Pre-Depends','')).split(','):
        opts=[s.strip().split()[0].split(':')[0] for s in expr.split('|') if s.strip()]
        if not opts or any(a in virtual or a in installed or a in chosen for a in opts): continue
        cand=next((x for x in opts if x in packages),None)
        if not cand:
            if not any(a.startswith(('perlapi-','python3-cffi-backend-api')) for a in opts):print('VIRTUAL',k,opts)
            continue
        todo.append(cand)
print('Debs',len(chosen),round(sum(int(x['Size']) for x in chosen.values())/2**20,1),'MiB',flush=True)

def get(k):
    f=chosen[k]
    name=f['Filename'].split('/')[-1]
    out=DEST/name
    if not out.is_file() or sha256(out.read_bytes()).hexdigest()!=f['SHA256']:
        url=f['mirror']+f['Filename']
        subprocess.run(['curl.exe','--retry','4','--retry-all-errors','--max-time','360','-fsSL',url,'-o',out],check=True)
    if sha256(out.read_bytes()).hexdigest()!=f['SHA256']:raise ValueError(name)
    return dict(name=k,version=f['Version'],url=f['mirror']+f['Filename'],size=int(f['Size']),sha256=f['SHA256'])

if '--get' in sys.argv:
    with ThreadPoolExecutor(7) as pool:
        result=list(pool.map(get,sorted(chosen)))
    Path('build/packages.lock.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
    print('Verified',len(result))
