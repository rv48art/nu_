"""Rebuild and test the optional, trusted-input Windows x64 language kit offline.

Requires Python 3.14+ for tar.zst and a verified local bootstrap of the OS build
tools. This does not install MSYS2 or change the Windows environment.
"""
from pathlib import Path, PurePosixPath
import argparse
import base64
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'.work'
TOOL=WORK/'tools/gpg/bin/gpgv.exe'
LOCK=ROOT/'tools/windows-native.lock.json'
SIGNER='5F944B027F7FE2091985AA2EFA11531AA0AA7F57'
KEYRING='58580032786f8daa97169936b1435e36e56427170d1e4f1fd7e6aa6987403364'
GPGV='fa18faa5d476139ef4c7c87308d25cc9c16bf72bae4181e11e5d527258a32b26'
FLAGS=['-std=c11','-O2','-Wall','-Wextra','-Wformat','-Werror=format-security',
       '-D_FORTIFY_SOURCE=2','-fstack-protector-strong',
       '-Wl,--nxcompat,--dynamicbase,--high-entropy-va,--tsaware,--no-insert-timestamp',
       '-static','-s']
LIBS=['-lm','-lz','-lcrypto','-lws2_32','-lbcrypt','-lcrypt32','-ladvapi32','-luser32','-lgdi32','-pthread']

def require(ok,detail):
    if not ok:raise ValueError(detail)

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def verified(folder):
    pins=json.loads(LOCK.read_text('utf8'))
    require(len(pins)==len(set(r['name'] for r in pins))==24,'Unexpected package count')
    require(digest(TOOL)==GPGV,'Bootstrap the verification tools first')
    key=folder/'keys.gpg'
    require(digest(key)==KEYRING,'Unexpected MSYS2 verification keyring')
    def signature(path):
        cmd=[TOOL,'--homedir',WORK/'gph','--status-fd','1','--keyring',key,str(path)+'.sig',path]
        out=subprocess.run(cmd,capture_output=True,timeout=60,check=True)
        status=out.stdout.decode('utf8')
        keys=[line.split()[-1] for line in status.splitlines() if line.startswith('[GNUPG:] VALIDSIG ')]
        require(keys==[SIGNER] and not any(s in status for s in ('EXPKEYSIG','REVKEYSIG','BADSIG','ERRSIG')),path.name)
    index=folder/'ucrt64.db'
    signature(index)
    inputs={}
    with tarfile.open(index,'r:*') as archive:
        for record in archive:
            if record.name.endswith('/desc') and record.isfile():
                block=archive.extractfile(record).read().decode('utf8')
                fields={p.split('\n')[0]:p.split('\n')[1] for p in block.strip().split('\n\n')
                        if p.startswith('%') and '\n' in p}
                name=fields.get('%FILENAME%')
                if name:inputs[name]=fields.get('%SHA256SUM%')
    for pin in pins:
        name=pin['name']
        require(re.fullmatch(r'mingw-w64-ucrt-x86_64-[a-zA-Z0-9.+~_-]+\.pkg\.tar\.zst',name),name)
        p=folder/name
        require(inputs[name]==pin['sha256']==digest(p) and pin['bytes']==p.stat().st_size,name)
        signature(p)
    print('PASS  Signed MSYS2 UCRT64 index and all 24 pinned package signatures and digests',flush=True)
    return [folder/pin['name'] for pin in pins]

def expand(files,root):
    def safe(name):
        parts=PurePosixPath(name).parts
        require(name.startswith('ucrt64/') and ':' not in name and '\\' not in name and
                all(x not in ('','..','.') and x.rstrip(' .')==x for x in parts),name)
        return root.joinpath(*parts)
    links=[]
    for f in files:
        with tarfile.open(f,'r|*') as tar:
            for m in tar:
                if not m.name.startswith('ucrt64/'):continue
                dst=safe(m.name)
                if 'share' in dst.relative_to(root).parts and 'licenses' not in dst.relative_to(root).parts:continue
                if m.islnk():
                    links.append((dst,safe(m.linkname)))
                elif m.isfile():
                    dst.parent.mkdir(parents=True,exist_ok=True)
                    with dst.open('wb') as out:shutil.copyfileobj(tar.extractfile(m),out)
    for dst,src in links:
        if not dst.exists() and src.is_file():
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dst)

def run_tests(exe,env):
    data=json.loads((ROOT/'android/vectors.json').read_text('utf8'))
    sys.path[:0]=[str(ROOT/'sdk'),str(ROOT/'studio')]
    import nu_language as n
    import recipes
    def check(payload,expected):
        file=exe.parent/'sample.vm'
        file.write_bytes(n.unpack(payload))
        proc=subprocess.run([exe,file],stdin=subprocess.DEVNULL,timeout=10,capture_output=True,
                            env=env,cwd=exe.parent,check=True)
        values=proc.stdout.decode('utf8').splitlines()
        require(len(expected)==len(values),'Output count mismatch')
        for left,right in zip(expected,values,strict=True):
            if type(left)==float:require(math.isclose(left,float(right),rel_tol=1e-10,abs_tol=1e-8),'Float')
            else:require(str(left)==right,'Output mismatch')
    for row in data['symbols']+data['programs']:
        for key in ('source','glyphs'):
            check(n.optimized(n.compile_text(row[key])),row['expected'])
        check(base64.b64decode(row['nub_base64'],validate=True),row['expected'])
    print('PASS  267 native Windows checks with source names, glyphs and compiled bytes',flush=True)
    for name in recipes.PROGRAMS:
        code=n.compile_text(recipes.source(name))
        check(n.optimized(code),n.execute(code))
    print('PASS  Native Windows output matched all',len(recipes.PROGRAMS),'OS previews',flush=True)

def package(root,exe):
    folder=WORK/'language'
    base=folder/'nu_1.0.90_Language_Kit.zip'
    target=folder/'nu_1.0.90_Windows_x64.zip'
    with zipfile.ZipFile(base) as z:
        prefix='nu_ Language Kit/'
        require(all(name.startswith(prefix) for name in z.namelist()),'Unexpected base kit')
        items={f[len(prefix):]:z.read(f) for f in z.namelist() if f!=prefix+'SHA256SUMS'}
    for rel in ('sdk/native.c','sdk/nu_language.py','sdk/np1_native.h','sdk/container_native.h','tools/nu.py'):
        require(items[rel]==(ROOT/rel).read_bytes(),'Refresh portable language kit')
    items['sdk/native.exe']=exe.read_bytes()
    items['sdk/SHA256SUMS']+=(digest(exe)+'  ./native.exe\n').encode()
    items['tools/windows-native.lock.json']=LOCK.read_bytes()
    notices=root/'ucrt64/share/licenses'
    for f in notices.rglob('*'):
        if f.is_file():items['third-party/'+f.relative_to(notices).as_posix()]=f.read_bytes()
    items['Windows.md']=(ROOT/'tools/templates/windows-native.md').read_bytes()
    items['SHA256SUMS']=''.join(hashlib.sha256(items[k]).hexdigest()+'  '+k+'\n' for k in sorted(items)).encode('utf8')
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=8) as z:
        for key,payload in sorted(items.items()):z.writestr('nu_ Windows x64/'+key,payload)
    with zipfile.ZipFile(target) as z:require(z.testzip() is None,'Corrupt ZIP')
    print('Native executable SHA-256',digest(exe))
    print(target.name,len(items),'files',target.stat().st_size,'bytes',digest(target))

def compile_and_test(kit,root):
    """Compile in an isolated output directory using a prepared UCRT64 kit."""
    bindir=kit/'ucrt64/bin'
    exe=root/'native.exe'
    win=Path(os.environ['SystemRoot'])
    env={'SystemRoot':str(win),'WINDIR':str(win),'PATH':os.pathsep.join(map(str,[bindir,win/'System32',win])),
         'TMP':str(root),'TEMP':str(root)}
    def tool(app,*args):
        return subprocess.run([bindir/(app+'.exe'),*args],check=True,cwd=root,env=env,
                              stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,timeout=240).stdout.decode('utf8')
    print(tool('cc','--version').splitlines()[0])
    tool('cc',*FLAGS,'-o',exe,ROOT/'sdk/native.c',*LIBS)
    report=tool('objdump','-p',exe)
    for k in ('HIGH_ENTROPY_VA','DYNAMIC_BASE','NX_COMPAT'):require(k in report,k)
    deps=re.findall(r'DLL Name:\s*(\S+)',report)
    require(deps and all(re.fullmatch(r'(?:api-ms-win-crt-[a-z0-9-]+|advapi32|crypt32|kernel32|bcrypt|user32|ws2_32)\.dll',s,re.I) for s in deps),'Review executable dependencies')
    print('PASS  ASLR, high entropy, NX compatibility and Windows system imports')
    run_tests(exe,env)
    return exe

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,default=ROOT.parent/'build-inputs')
    args=parser.parse_args()
    require(os.name=='nt' and sys.version_info>=(3,14),'Use Windows x64 with Python 3.14+')
    files=verified(args.inputs.resolve(strict=True)/'windows-native')
    temp=WORK/'tmp'
    temp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temp,prefix='win-build-') as name:
        root=Path(name)
        expand(files,root)
        exe=compile_and_test(root,root)
        # The static GUI host is built from the same signed compiler inputs.
        sys.path.insert(0,str(ROOT/'tools'))
        import apphost
        from app import windows_template
        test_host=root/'fresh-app.exe'
        windows_template.build(test_host,root)
        require(digest(test_host)==digest(ROOT/'tools/app/base-x64.exe')==apphost.HOST_HASH,
                'Rebuilt GUI template does not match the distributed host')
        print('PASS  app host rebuild and pinned host')
        package(root,exe)

if __name__=='__main__':main()
