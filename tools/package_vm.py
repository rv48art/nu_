"""Assemble the private Windows VM runtime and compile both the shipping launcher and an optional capture build."""
from pathlib import Path
import argparse, hashlib, subprocess, shutil, os
BASE=Path(__file__).resolve().parents[1]
os.chdir(BASE)
import json, sys
sys.path.insert(0,str(BASE/'tools'))
import msys_runtime
WORK=BASE/'.work'
CSC=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def copy(fromfile,out):
    out.parent.mkdir(parents=True,exist_ok=True)
    if not out.exists() or fromfile.stat().st_size!=out.stat().st_size or sha(fromfile)!=sha(out):
        shutil.copyfile(fromfile,out)
def package(dest,images):
    rt=dest/'runtime'
    source=WORK/'tools/qemu'
    record=json.loads(msys_runtime.LOCK.read_text('utf8'))
    msys_runtime.check(source,record)
    for name in record['files']:
        copy(source/name,rt/'qemu'/name)
    msys_runtime.check(rt/'qemu',record)
    ovmf=WORK/'tools/ovmf/usr/share'
    for f in (ovmf/'OVMF').glob('*.fd'):copy(f,rt/'firmware'/f.name)
    copy(ovmf/'doc/ovmf/copyright',rt/'firmware'/'copyright')
    for edition in images:
        src=WORK/'iso'/edition
        image=src/('nu_OS_2.0-rc4_'+edition+'_amd64.iso')
        expected=Path(str(image)+'.sha256').read_text().split()[0]
        if sha(image)!=expected:raise ValueError('Invalid ISO checksum')
        copy(image,dest/'images'/image.name)
        copy(Path(str(image)+'.sha256'),dest/'images'/(image.name+'.sha256'))
        if (src/'reports/nu-black.png').exists():copy(src/'reports/nu-black.png',WORK/'wall.png')

def compile_exe(dest,qa):
    msys_runtime.check(dest/'runtime/qemu',json.loads(msys_runtime.LOCK.read_text('utf8')))
    wall=WORK/'wall.png'
    if not wall.exists():raise FileNotFoundError('Build an ISO first for the wallpaper')
    paths=sorted(x for x in (dest/'runtime').rglob('*') if x.is_file())
    paths+=sorted((dest/'images').glob('*.iso'))
    source=WORK/'Trusted.cs'
    source.write_text('using System.Collections.Generic;\nnamespace NuMachine { internal static class Trusted { public static readonly Dictionary<string,string> Hashes=new Dictionary<string,string>{\n'+
                      ''.join('    {@"'+str(p.relative_to(dest))+'","'+sha(p)+'"},\n' for p in paths)+'};}}\n')
    print('Embedding SHA-256 for',len(paths),'files')
    args=[str(CSC),'/nologo','/target:winexe','/platform:x64','/optimize+','/warn:4','/utf8output','/codepage:65001',
          '/reference:System.Windows.Forms.dll','/reference:System.Drawing.dll','/reference:System.Web.Extensions.dll',
          '/resource:typography/fonts/NuMono-Regular.ttf,NuMono-Regular.ttf',
          '/resource:typography/fonts/OFL.txt,NuMono-OFL.txt',
          '/resource:'+str(wall)+',wall.png','/win32manifest:launcher/app.manifest']
    if (BASE/'launcher/nu.ico').exists():args+=['/win32icon:launcher/nu.ico']
    sources=[str(x) for x in sorted((BASE/'launcher').glob('*.cs'))]+[str(source)]
    subprocess.run(args+['/out:'+str(dest/'Start nu_ OS.exe')]+sources,check=True)
    if qa:subprocess.run(args+['/define:QA','/out:'+str(dest/'Capture QA.exe')]+sources,check=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--qa',action='store_true')
    p.add_argument('--destination',default='stage')
    p.add_argument('--images',nargs='*',choices=['Open','Hardware'],default=['Open','Hardware'])
    p.add_argument('--files-only',action='store_true')
    p.add_argument('--compile-only',action='store_true')
    a=p.parse_args()
    dest=(WORK/a.destination).resolve()
    if not dest.is_relative_to(WORK) or dest==WORK:raise ValueError('Specify a private staging folder inside .work')
    if not a.compile_only:package(dest,a.images)
    if not a.files_only:compile_exe(dest,a.qa)
