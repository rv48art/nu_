"""Import verified local game and app source into a nu_ collection.

Use tools/nu.py project to build a project from a completed collection.
A lock file maps safe relative paths to the expected SHA-256 or is created
by the user in the source tree. No code from the project runs here.
"""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import time

SDK = Path(__file__).resolve().parents[1]/"sdk"
sys.path.insert(0,str(SDK))
import nu_asset

SOURCE_TYPES = {
    ".gd":"godot", ".gdshader":"shader", ".gdshaderinc":"shader",
    ".cs":"csharp", ".h":"cpp", ".hpp":"cpp", ".inc":"cpp",
    ".c":"c", ".cpp":"cpp", ".cc":"cpp", ".java":"java", ".aidl":"aidl",
    ".kt":"kotlin", ".kts":"kotlin", ".py":"python", ".swift":"swift",
    ".js":"javascript", ".cjs":"javascript", ".mjs":"javascript", ".jsx":"javascript",
    ".ts":"typescript", ".mts":"typescript", ".tsx":"tsx",
    ".html":"html", ".css":"css", ".sh":"shell", ".ps1":"powershell",
    ".svg":"xml", ".xml":"xml", ".wxs":"xml", ".plist":"xml", ".csproj":"xml",
    ".manifest":"xml", ".xcprivacy":"xml", ".json":"json", ".gltf":"json",
    ".rs":"rust", ".lua":"lua", ".vue":"html",
}
# Gradle, launchers and executable scripts with no extension use shebangs.
TYPES = {".nu":"nu", **SOURCE_TYPES}
def digest(path):
    with path.open("rb") as src:
        sha=hashlib.sha256()
        while data:=src.read(1024*1024):sha.update(data)
        return sha.hexdigest()

def validate_rel(path):
    parts=path.split("/")
    if not path or path.startswith("/") or re.search(r'[\\:*?"<>|\x00-\x1f]',path) or any(
        p in ("",".","..") or p[-1] in ". " or re.fullmatch(r'(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])',p.split(".")[0]) for p in parts):
        raise ValueError(f"unsafe project path {path!r}")
    return path

def kind(path, source):
    ext=PurePosixPath(path).suffix.lower()
    if ext in TYPES:
        return TYPES[ext]
    if not ext:
        with source.open("rb") as f:b=f.readline(128)
        if b.startswith(b"#!"):
            return "python" if b"python" in b else "shell"
    return "asset"

def commit(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as t:
        temp=Path(t.name)
        t.write((json.dumps(data,ensure_ascii=False,indent=1,sort_keys=True)+"\n").encode())
    try:
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)

def asset(src, dst, sha):
    # Resources are addressed by their *compiled* bytes. Two identical copies
    # are imported and verified once, even if installed in different engines.
    new=not dst.exists()
    if new:
        dst.parent.mkdir(exist_ok=True,parents=True)
        with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as out:
            tmp=Path(out.name)
        try:
            with tmp.open("w+b",buffering=262144) as out,src.open("rb",buffering=262144) as f:
                nu_asset.import_stream(f,out,src.suffix.lower())
                out.seek(0)
                family,size,same=nu_asset.compile_stream(out)
            if same!=sha:
                raise ValueError(f"asset round trip failed for {src.name}")
            if not dst.exists():
                tmp.rename(dst)
        finally:
            tmp.unlink(missing_ok=True)
    else:
        with dst.open("rb",buffering=262144) as encoded:
            family,size,same=nu_asset.compile_stream(encoded)
        if same!=sha:
            raise ValueError(f"shared resource has been edited for {src.name}")
    return family,size

def convert(root,lock,collection,project,phase="both",known=None,*,resource_roots=()):
    # Preserve vendor inputs as exact resources. Their original compilers and
    # licences still apply. Never interpret a pattern as a filesystem glob.
    keep=tuple(validate_rel(v)+"/" for v in resource_roots)
    if not re.fullmatch(r"[a-z0-9_-]{1,63}",project):
        raise ValueError("use a short lowercase project name")
    expected=json.loads(lock.read_bytes())
    if not expected or len(expected)!=len({p.casefold() for p in expected}):
        raise ValueError("empty or ambiguous project")
    known={} if known is None else known
    base=collection/"projects"/project
    parts=collection/"records"/project
    assets,modules={},{}
    started=time.monotonic()
    for path,sha in sorted(expected.items()):
        validate_rel(path)
        if not re.fullmatch("[0-9a-f]{64}",sha):
            raise ValueError("invalid digest")
        src=root/path
        typ="asset" if keep and path.startswith(keep) else kind(path,src)
        if typ=="asset" and phase=="units" or typ!="asset" and phase=="assets":
            continue
        if typ=="asset" and sha in known:
            assets[path]=known[sha]
            continue
        if src.is_symlink() or src.resolve()!=src or not src.is_file():
            raise ValueError("not a regular project input: "+path)
        if typ=="asset":
            res=collection/"resources"/sha[:2]/(sha+".nu")
            family,size=asset(src,res,sha)
            assets[path]=known[sha]=[sha,size,family]
        else:
            info=src.stat()
            if info.st_size>64<<20:
                raise ValueError("large program requires review: "+path)
            data=src.read_bytes()
            if hashlib.sha256(data).hexdigest()!=sha:
                raise ValueError("source changed: "+path)
            rel="source/"+path+("" if typ=="nu" else ".nu")
            if len(str(base/rel))>244:
                key=hashlib.sha256(path.encode()).hexdigest()[:20]
                rel="deep/"+key+"-"+src.name[-40:]+".nu"
            out=base/rel
            out.parent.mkdir(parents=True,exist_ok=True)
            if typ=="nu":
                text=data
                metrics={}
            else:
                import nu_unit
                import nu_translate
                text,metrics=nu_translate.translate(data,typ)
                built=nu_unit.emit(text)
                if built!=data:
                    raise ValueError(f"unit round trip failed for {project}/{path}")
            if out.exists() and out.read_bytes()!=text:
                raise ValueError("protect edited output: "+str(out))
            if not out.exists():
                with out.open("xb") as f:f.write(text)
            modules[path]=[sha,len(data),typ,rel,metrics]
    if phase!="units":commit(parts/"assets.json",assets)
    if phase!="assets":commit(parts/"units.json",modules)
    if (parts/"assets.json").exists() and (parts/"units.json").exists():
        a=json.loads((parts/"assets.json").read_bytes())
        m=json.loads((parts/"units.json").read_bytes())
        if set(a)&set(m) or {k:v[0] for k,v in {**a,**m}.items()}!=expected:
            raise ValueError("project index and source lock differ")
        commit(base/"project.json",dict(version=1,name=project,assets=a,units=m))
    print("VERIFIED",project,len(assets),"resources",len(modules),"units",round(time.monotonic()-started,1),"s",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("lock",type=Path)
    p.add_argument("collection",type=Path)
    p.add_argument("project")
    p.add_argument("--phase",choices=["assets","units","both"],default="both")
    p.add_argument("--resources-under",dest="resource_roots",metavar="DIR",action="append",default=[],
                   help="keep a dependency directory as byte-preserving resources (repeatable)")
    a=p.parse_args()
    convert(a.source.resolve(),a.lock,a.collection.resolve(),a.project,a.phase,resource_roots=a.resource_roots)
