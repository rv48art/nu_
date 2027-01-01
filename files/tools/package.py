"""Build the stand-alone per-user Windows reader, portable tree and optional isolated test installer."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import shutil
import stat

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
sys.path[:0]=[str(HERE),str(BASE/"desktop/windows")]
import add_readers
import runtime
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

def populate(kit,inputs,notices):
    if kit.exists():raise FileExistsError("Build in a new directory")
    kit.mkdir(parents=True)
    subprocess.run([sys.executable,"-IB",str(BASE/"desktop/windows/runtime.py"),str(inputs/"runtime-inputs"),str(kit/"runtime")],check=True)
    add_readers.add(inputs/"pdf-inputs",kit)
    for p in (BASE/'sdk').glob("*.py"):
        if not p.name.startswith("test"):copy(p,kit/"sdk"/p.name)
    copy(BASE/"sdk/examples/Read.nu",kit/"sdk/examples/Read.nu")
    for p in (BASE/"sdk/Files").iterdir():copy(p,kit/"sdk/Files"/p.name)
    for name in ("NuMono-Regular.ttf","OFL.txt"):copy(BASE/"typography/fonts"/name,kit/"sdk/fonts"/name)
    for p in (BASE/"studio").glob("file_*.py"):copy(p,kit/"studio"/p.name)
    for name in ("LICENSE","FREEWARE.md"):copy(BASE/name,kit/name)
    for name in ("apphost.py","app/Program.java","app/base-x64.exe"):
        copy(BASE/"tools"/name,kit/"tools"/name)
    for name in ("Machine.java","Nu.java"):copy(BASE/"mobile/src/art/nu/home"/name,kit/"tools/app"/name)
    copy(BASE/"files/android/res/drawable/mark.xml",kit/"tools/app/mark.xml")
    copy(BASE/"files/Start here.txt",kit/"Start here.txt")
    copy(BASE/"files/Components.txt",kit/"notices/Components.txt")
    copy(BASE/"desktop/windows/python.json",kit/"notices/python.json")
    (kit/"notices/readers.json").write_text(json.dumps(add_readers.LOCK,indent=2)+"\n",encoding="utf-8")
    for name in ("LGPLv2.1.txt","LGPLv3.txt"):copy(notices/name,kit/"notices"/name)
    csc=Path(os.environ["SystemRoot"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    src=BASE/"files/windows"
    subprocess.run([str(csc),"/nologo","/optimize+","/target:winexe","/platform:x64",
                   "/win32manifest:"+str(src/"app.manifest"),"/win32icon:"+str(BASE/"launcher/nu.ico"),
                   "/out:"+str(kit/"nu_ Files.exe"),"/r:System.Windows.Forms.dll",str(src/"Files.cs")],check=True)
    subprocess.run([str(kit/"nu_ Files.exe"),"--check"],cwd=kit,check=True,timeout=90)
    print("Verified reader and encoder",flush=True)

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
    target=root/("Reader QA.exe" if test else "Install nu_ Files 0.1.1.exe")
    if target.exists():raise FileExistsError(target)
    body=(BASE/"files/windows/Files.nsi").read_text(encoding="utf8")
    mappings={"APP_ICON":BASE/"launcher/nu.ico","OUTPUT_EXE":target,"PAYLOAD_LIST":data/"payload.nsh",
              "REMOVAL_LIST":data/"removal.nsh","KIB_SIZE":(total+1023)//1024,
              "TEST_PATH":verified(root/"Test install") if test else "DISABLED"}
    for key,value in mappings.items():
        if key not in body:raise ValueError(key)
        body=body.replace(key,str(value))
    script=data/("test.nsi" if test else "setup.nsi")
    script.write_text(("!define NU_TEST\n" if test else "")+body,encoding="utf-8-sig")
    subprocess.run([str(nsis/"makensis.exe"),"/V2",str(script)],check=True,cwd=data)
    print(target.name,len(files),"files",target.stat().st_size,"bytes",sha(target),flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for arg in ("nsis","inputs","notices","out"):ap.add_argument(arg,type=Path)
    ap.add_argument("--qa",action="store_true",help="also build a registry-free test installer")
    args=ap.parse_args()
    root=verified(args.out.absolute())
    if root.exists():raise FileExistsError("Use a new empty build path")
    kit=root/"nu_ Files"
    populate(kit,args.inputs.resolve(),args.notices.resolve())
    if args.qa:build(args.nsis.resolve(),root,kit,True)
    build(args.nsis.resolve(),root,kit,False)
