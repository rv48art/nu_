"""Verify the frozen Debian build inputs and unpack portable tools for a fresh local build.
Runs entirely offline. This is a rebuild of a dated snapshot, not an update service.
"""
from pathlib import Path
import argparse, hashlib, io, json, lzma, os, re, shutil, subprocess, sys, tarfile

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0,str(ROOT/'tools'))
import msys_runtime
WORK=ROOT/'.work'
DATA=WORK/'downloads'
TOOLS=WORK/'tools'
POOL=WORK/'debs'
CDBASE='debian-live-13.8.0-amd64-xfce.iso'
CDHASH='71e9088e8ed73828d77c28a2f6da8b0d1885c0fe669ef359beb1aa92316358786e1cf15cfa9fe2fc84f1746dc38275acbe56f1aad67496b8e6be73c716fcbd45'
INSTALLERS={
    '7.exe':'9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec',
    'gpg.exe':'ea6f9dee2cccd83287432625b8b399173805add81d27067fcaf019c0c4da1ad8',
}
# Fingerprints of the primary keys. Reject a valid signature by any other key.
SIGNED=[
    ('sha512.sign','sha512',['debian-cd.asc.gpg'],{'DF9B9C49EAA9298432589D76DA87E80D6294BE9B'}),
    ('deb',None,['deb12.gpg','debkey.gpg','releasekey.gpg'],
        {'B8B80B5B623EAB6AD8775C45B7C5D7D6350947F8','04B54C3CDCA79751B16BC6B5225629DF75B188BD','41587F7DB8C774BCCF131416762F67A0B2C39DE4'}),
    ('trixie.sec',None,['sec12.gpg','secKey.gpg'],
        {'05AB90340C0C5E797F44A8C8254CF3B5AEC0A8F0','5E04A1E3223A19A20706E20F9904613D4CCE68C6'})
]
METADATA=['7.yaml','gpg.sha','sha512','sha512.sign','deb','trixie.main','trixie.sec','trixie.sec.main',
          'debian-cd.asc.gpg','deb12.gpg','debkey.gpg','releasekey.gpg','sec12.gpg','secKey.gpg',
          'src.main','src.main.fw','src.sec','src.sec.fw','fw.main','fw.sec']
LOCK=json.loads((ROOT/'build/packages.lock.json').read_text())
def digest(path,method='sha256'):
    with path.open('rb') as f:return hashlib.file_digest(f,method).hexdigest()
def check(path,expected):
    if digest(path,'sha512' if len(expected)==128 else 'sha256')!=expected:
        raise ValueError('Hash mismatch for '+path.name)
def copy(src,dst):
    if src.resolve()==dst.resolve():return
    if dst.exists():
        if dst.stat().st_size==src.stat().st_size and digest(src)==digest(dst):return
        raise FileExistsError('Refusing to overwrite '+str(dst))
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dst)
GUARD=json.loads((ROOT/'build/guard.lock.json').read_text('utf8'))
def guard_inputs():
    root=WORK/'guard'
    if set(x.name for x in root.iterdir())!=set(GUARD):raise ValueError('Unexpected Guard files')
    for item,want in GUARD.items():
        check(root/item,want)
    for payload in ['clamav-1.4.7.linux.x86_64.deb','clamav-1.4.7.tar.gz']:
        statuses=execute([TOOLS/'gpg/bin/gpgv.exe','--homedir',WORK/'gph','--status-fd','1',
                         '--keyring',root/'cisco-talos.gpg',root/(payload+'.sig'),root/payload])
        if len(re.findall(r'^\[GNUPG:\] VALIDSIG 5BADCA2665EF59DCF8A23D8B707F0DB480836771 ',statuses,re.M))!=1:
            raise ValueError('Wrong Talos signer for '+payload)
        print('Verified Talos signature and SHA-256 for',payload)
    print('Guard inputs verified against lock. sigtool verifies three CVD signatures in both build guests.')
def transfer(src,dst):
    for name in GUARD:
        copy(src/'guard'/name,dst/'guard'/name)
    for name in [*INSTALLERS,*METADATA,CDBASE]:
        copy(src/'downloads'/name,dst/'downloads'/name)
    runtime=json.loads(msys_runtime.LOCK.read_text('utf8'))
    for name in ['keys.gpg','ucrt64.files','ucrt64.files.sig',
                 *(key+suffix for key in runtime['packages'] for suffix in ('','.sig'))]:
        msys_runtime.validate(src/'windows-runtime',name)
        copy(src/'windows-runtime'/name,dst/'windows-runtime'/name)
    for p in LOCK:
        name=p['url'].rsplit('/',1)[1]
        copy(src/'debs'/name,dst/'debs'/name)
def execute(cmd):
    r=subprocess.run(cmd,capture_output=True,encoding='utf8',errors='replace')
    if r.returncode:raise RuntimeError('Tool failed: '+str(cmd[0])+'\n'+r.stdout[-700:]+r.stderr[-700:])
    return r.stdout
def unpack_tools():
    for name,expected in INSTALLERS.items():check(DATA/name,expected)
    seven=TOOLS/'7'
    seven.mkdir(exist_ok=True,parents=True)
    archive=WORK/'tmp/seven.7z'
    blob=(DATA/'7.exe').read_bytes()
    marker=blob.rfind(bytes.fromhex('377abcaf271c'))
    if marker<0:raise ValueError('7-Zip payload absent')
    archive.write_bytes(blob[marker:])
    check(archive,'4a4a2266b45b3be19d575ff4ac899b03fb0e7ea9fd11248c58fb3227c208e40e')
    execute([Path(os.environ['WINDIR'])/'System32/tar.exe','-xf',archive,'-C',seven])
    z=seven/'7z.exe'
    check(z,'dc0493429fe28136fcb177a0e77c9875cbb3b0bff5f2f8eeba4df302e98cef76')
    check(seven/'7z.dll','500db9eb17f3c21b729ba41dd02ecfe1823da05028c7e4ba129084cc74cc364e')
    execute([z,'x',DATA/'gpg.exe','-o'+str(TOOLS/'gpg'),'-aoa','-y','-bso0'])
    check(TOOLS/'gpg/bin/gpgv.exe','fa18faa5d476139ef4c7c87308d25cc9c16bf72bae4181e11e5d527258a32b26')
    msys_runtime.prepare(WORK/'windows-runtime',TOOLS/'qemu')
    print('Portable build tools verified. No system installations.')
def trust():
    (WORK/'gph').mkdir(exist_ok=True)
    for sig,payload,keys,expected in SIGNED:
        cmd=[TOOLS/'gpg/bin/gpgv.exe','--homedir',WORK/'gph','--status-fd','1']
        for k in keys:cmd.extend(['--keyring',DATA/k])
        cmd.append(DATA/sig)
        if payload:cmd.append(DATA/payload)
        valid=[x for x in execute(cmd).splitlines() if x.startswith('[GNUPG:] VALIDSIG ')]
        if {x.split()[-1] for x in valid}!=expected:raise ValueError('Signer mismatch '+sig)
        print(sig,'signatures verified:',*sorted(expected))
    if not any(row.split()==[CDHASH,CDBASE] for row in (DATA/'sha512').read_text().splitlines()):
        raise ValueError('Live base not in the signed Debian SHA512SUMS')
    check(DATA/CDBASE,CDHASH)
    print(CDBASE,'SHA-512 verified')
    for release,source,firmware in [('deb','src.main','fw.main'),('trixie.sec','src.sec','fw.sec')]:
        doc=(DATA/release).read_text('utf8')
        for file,field in [(source,'main/source/Sources.xz'),(source+'.fw','non-free-firmware/source/Sources.xz'),
                           (firmware,'non-free-firmware/binary-amd64/Packages.xz')]:
            path=DATA/file
            if not re.search(r'^ '+digest(path)+r' +'+str(path.stat().st_size)+' '+re.escape(field)+r'$',doc,re.M):
                raise ValueError('Invalid source or firmware index '+file)
            print(file,'matched signed',field)
    pool={p['url']:p for p in LOCK}
    if len(pool)!=len(LOCK):raise ValueError('Repeated download')
    for name,release,mirror in [('trixie.main','deb','debian'),('trixie.sec.main','trixie.sec','debian-security')]:
        path=DATA/name
        expected=digest(path)
        doc=(DATA/release).read_text('utf8')
        if not re.search(r'^ '+expected+r' +'+str(path.stat().st_size)+r' main/binary-amd64/Packages.xz$',doc,re.M):
            raise ValueError('Invalid index '+name)
        with lzma.open(path,'rt',encoding='utf8') as f:
            fields={}
            for line in f:
                if line=='\n':
                    url='https://deb.debian.org/'+mirror+'/'+fields.get('Filename','')
                    if url in pool:
                        p=pool.pop(url)
                        if (fields['SHA256'],fields['Package'],fields['Version'],int(fields['Size']))!=(p['sha256'],p['name'],p['version'],p['size']):
                            raise ValueError(url)
                        check(POOL/url.rsplit('/',1)[-1],p['sha256'])
                    fields={}
                elif line.startswith(('SHA256: ','Filename: ','Package: ','Version: ','Size: ')):
                    key,val=line.rstrip().split(': ',1);fields[key]=val
        print(name,'matches',next(l for l in doc.splitlines() if l.startswith('Date:')))
    if pool:raise ValueError('Package outside authenticated indexes: '+next(iter(pool)))
    if set(x.name for x in POOL.iterdir())!={x['url'].rsplit('/',1)[-1] for x in LOCK}:
        raise ValueError('Unexpected files in package pool')
    print('Verified',len(LOCK),'locked packages')
def unpack_base():
    boot=WORK/'boot'
    z=TOOLS/'7/7z.exe'
    execute([z,'x',DATA/CDBASE,'-o'+str(boot),'-aoa','-y','-bso0','live/vmlinuz','live/initrd.img','live/filesystem.packages'])
    for file in ['vmlinuz','initrd.img','filesystem.packages']:
        if not (boot/'live'/file).is_file():raise FileNotFoundError(file)
    deb=next(POOL.glob('ovmf_*.deb'))
    with deb.open('rb') as f:
        if f.read(8)!=b'!<arch>\n':raise ValueError('Debian archive header')
        while True:
            header=f.read(60)
            if len(header)!=60 or header[58:]!=bytes([96,10]):raise ValueError('Missing firmware payload')
            size=int(header[48:58].strip())
            if not 0<size<=deb.stat().st_size:raise ValueError('Unexpected member length')
            body=f.read(size)
            if size%2:f.read(1)
            if header.startswith(b'data.tar.'):break
    with tarfile.open(fileobj=io.BytesIO(body),mode='r:*') as archive:
        for path in ['usr/share/doc/ovmf/copyright',*('usr/share/OVMF/'+f for f in
            ['OVMF_CODE_4M.fd','OVMF_CODE_4M.secboot.fd','OVMF_VARS_4M.fd','OVMF_VARS_4M.ms.fd'])]:
            target=TOOLS/'ovmf'/path
            target.parent.mkdir(exist_ok=True,parents=True)
            data=archive.extractfile('./'+path).read()
            target.write_bytes(data)
    print('Boot kernel, initramfs, package baseline and UEFI firmware ready')
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,default=ROOT.parent/'build-inputs')
    parser.add_argument('--check-only',action='store_true')
    parser.add_argument('--export',action='store_true',help='Save the current verified inputs to .work/stage/build-inputs.')
    args=parser.parse_args()
    (WORK/'tmp').mkdir(exist_ok=True,parents=True)
    if not args.check_only and not args.export:
        transfer(args.inputs.resolve(),WORK)
        unpack_tools()
    else:
        msys_runtime.prepare(WORK/'windows-runtime',TOOLS/'qemu')
    for name,expected in INSTALLERS.items():check(DATA/name,expected)
    trust()
    guard_inputs()
    if args.export:transfer(WORK,WORK/'stage/build-inputs')
    elif not args.check_only:unpack_base()
    print('Complete')
if __name__=='__main__':main()
