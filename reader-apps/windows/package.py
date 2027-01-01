# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a portable kit and per-user installer from the OS source and pinned inputs."""
import argparse,hashlib,json,os,shutil,stat,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent
NSIS={"makensis.exe":"f497e92deb9f179f7b8f7553fcb3bd04f511bb2949e5e4a2aee80a10f7b20431",
      "Bin/makensis.exe":"42850802704ecb11163f7e0329d35ee54bd288953200d4966e226d572848cfc5"}

def sha(file):
    with file.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def copy(file,destination):
    destination.parent.mkdir(exist_ok=True,parents=True)
    if not file.is_file() or file.is_symlink() or destination.is_symlink():raise ValueError(file)
    shutil.copyfile(file,destination)
def verified(path):
    if any(v in str(path) for v in ['$','"','\r','\n','*','?']):raise ValueError("Unsupported installer path "+str(path))
    if path.absolute()!=path.resolve() or path.is_symlink() or (path.exists() and path.stat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError("Linked installer path "+str(path))
    return path

def populate(kit,base,inputs,notices):
    if kit.exists():raise FileExistsError("Build in a new directory")
    kit.mkdir(parents=True)
    subprocess.run([sys.executable,"-IB",str(base/"desktop/windows/runtime.py"),str(inputs/"runtime-inputs"),str(kit/"runtime")],check=True)
    for name in ('builder.py','reader.py','test_readers.py','verify.py','try_file.py','Modes.nu','Start here.txt','nu-reader.cmd'):
        copy(SOURCE/name,kit/name)
    for folder in ('host','examples','test','windows'):
        for p in (SOURCE/folder).iterdir():
            if p.is_file():copy(verified(p),kit/folder/p.name)
    for name in ('Machine.java','Nu.java'):copy(base/'mobile/src/art/nu/home'/name,kit/'host'/name)
    copy(base/'files/android/src/art/nu/files/Container.java',kit/'host/Container.java')
    copy(base/'files/android/res/drawable/mark.xml',kit/'host/mark.xml')
    for name in ('LICENSE','FREEWARE.md','launcher/nu.ico','tools/apphost.py','tools/native_windows.py',
                 'tools/windows-native.lock.json','typography/fonts/NuMono-Regular.ttf','typography/fonts/OFL.txt'):
        copy(base/name,kit/'support'/name)
    for p in (base/'sdk').glob('*.py'):
        if not p.name.startswith('test'):copy(p,kit/'support/sdk'/p.name)
    for name in ('native.c','fonts/NuMono-Regular.ttf','fonts/OFL.txt','Files/types.tsv','Files/Export.nu'):
        copy(base/'sdk'/name,kit/'support/sdk'/name)
    for name in ('LGPLv2.1.txt','LGPLv3.txt'):
        copy(notices/name,kit/'notices'/name)
    for p in (notices/'native').rglob('*'):
        if p.is_file():copy(verified(p),kit/'notices'/p.relative_to(notices))
    copy(base/'desktop/windows/python.json',kit/'notices/python.json')
    copy(HERE/'Components.txt',kit/'notices/Components.txt')
    csc=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(csc),'/nologo','/optimize+','/target:winexe','/platform:x64',
                    '/r:System.Windows.Forms.dll','/win32manifest:'+str(HERE/'app.manifest'),
                    '/win32icon:'+str(kit/'support/launcher/nu.ico'),'/out:'+str(kit/'nu_ File Apps.exe'),str(HERE/'Builder.cs')],check=True)
    index='\n'.join(sha(p)+'  '+p.relative_to(kit).as_posix() for p in sorted(kit.rglob('*')) if p.is_file())+'\n'
    (kit/'SHA256SUMS').write_text(index,encoding='utf8',newline='\n')
    subprocess.run([str(kit/'nu_ File Apps.exe'),'--check'],check=True,cwd=kit,timeout=140)
    print('Verified File Apps',flush=True)

def build(nsis,root,kit,test):
    for name,digest in NSIS.items():
        if sha(nsis/name)!=digest:raise ValueError("NSIS 3.11 required, digest changed for "+name)
    data=root/"packaging"
    data.mkdir(exist_ok=True)
    files=[];dirs=set();total=0
    for p in sorted(kit.rglob("*")):
        verified(p)
        if p.is_dir():
            dirs.add(p.relative_to(kit));continue
        if not p.is_file() or p.suffix.lower() in (".pyc",".p12",".key",".pfx",".jks"):raise ValueError(p)
        name=p.relative_to(kit)
        if len(str(name))>175:raise ValueError(name)
        files.append(name)
        total+=p.stat().st_size
    install=[];remove=[];last=None
    hashes={}
    for name in sorted(files,key=lambda n:(str(n.parent),str(n))):
        if last!=name.parent:
            last=name.parent
            install.append('SetOutPath "$INSTDIR'+('' if last==Path('.') else '\\'+str(last))+'"')
        install.append('File "'+str(kit/name)+'"')
        remove.append('Delete "$INSTDIR\\'+str(name)+'"')
        hashes[name.as_posix()]=sha(kit/name)
    for folder in sorted(dirs,key=lambda p:(-len(p.parts),str(p))):
        remove.append('RMDir "$INSTDIR\\'+str(folder)+'"')
    (data/"payload.nsh").write_text("\n".join(install)+"\n",encoding="utf-8-sig")
    (data/"removal.nsh").write_text("\n".join(remove)+"\n",encoding="utf-8-sig")
    (root/"payload.json").write_text(json.dumps(hashes,indent=2,sort_keys=True)+"\n",encoding="utf8")
    target=root/("Reader QA.exe" if test else "Install nu_ File Apps 0.1.0.exe")
    if target.exists():raise FileExistsError(target)
    body=(HERE/"Builder.nsi").read_text(encoding="utf8")
    mappings={"APP_ICON":kit/"support/launcher/nu.ico","OUTPUT_EXE":target,"PAYLOAD_LIST":data/"payload.nsh",
              "REMOVAL_LIST":data/"removal.nsh","KIB_SIZE":(total+1023)//1024,
              "TEST_PATH":verified(root/"Test install") if test else "DISABLED"}
    for key,value in mappings.items():
        if key not in body:raise ValueError(key)
        body=body.replace(key,str(value))
    script=data/("test.nsi" if test else "setup.nsi")
    script.write_text(("!define NU_TEST\n" if test else "")+body,encoding="utf-8-sig")
    subprocess.run([str(nsis/"makensis.exe"),"/V2",str(script)],check=True,cwd=data)
    print(target.name,len(files),"files",target.stat().st_size,"bytes",sha(target),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('nsis','os_source','inputs','notices','out'):p.add_argument(name,type=Path)
    p.add_argument('--qa',action='store_true')
    a=p.parse_args()
    root=verified(a.out.absolute())
    if root.exists():raise FileExistsError('Choose a new directory')
    kit=root/'nu_ File Apps'
    populate(kit,a.os_source.resolve(strict=True),a.inputs.resolve(strict=True),a.notices.resolve(strict=True))
    if a.qa:build(a.nsis.resolve(),root,kit,True)
    build(a.nsis.resolve(),root,kit,False)
