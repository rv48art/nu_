"""Import an OS source checkout and validate a full regeneration before host builds.

The offline engine importer requires tree-sitter language packs. Compiling from
the distributed collection uses only Python and the nu_ SDK. Existing targets
and edited source collections are never overwritten.
"""
from pathlib import Path
import argparse,sys,stat,os,json,shutil,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"sdk"),str(ROOT/"tools")]
import nu_project

COMPONENTS="android boot build create desktop files guard launcher mobile oidar overlay phone portal sdk shared studio tools typography upstream".split()
PLAIN="BUILD.md FREEWARE.md LICENSE NOTICE.md README.md SECURITY.md nu_.cmd".split()
SUPPORT=(".gitattributes",".gitignore","sdk/.github/workflows/build.yml")
FORBIDDEN={".jks",".p12",".key",".dpapi",".pfx",".pyc",".apk",".aab",".iso",".keystore",".pem",".kdbx",".env",".mobileprovision"}
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def listed(root):
    for name in COMPONENTS+PLAIN:
        p=root/name
        if not p.exists():raise ValueError("Missing "+name)
        for f in ([p] if p.is_file() else p.rglob("*")):
            rel=f.relative_to(root).as_posix()
            if rel.startswith("oidar/rv48/") or "__pycache__" in f.parts or rel in SUPPORT:continue
            if (f.is_symlink() or f.resolve()!=f or
                getattr(f.lstat(),"st_file_attributes",0)&stat.FILE_ATTRIBUTE_REPARSE_POINT):
                raise ValueError("Unexpected link "+rel)
            if f.is_dir():continue
            if (not f.is_file() or f.suffix.lower() in FORBIDDEN or f.name.startswith(".") or
                any(t.lower() in {"private","userdata","cache",".work"} for t in f.relative_to(root).parts)):
                raise ValueError("Unexpected input "+rel)
            nu_project.relative(rel)
            yield rel,f

def stage(collection,out,imports=False,*,edited=False):
    if out.exists() or os.path.lexists(out) or out.parent.resolve()!=out.parent:
        raise FileExistsError("Use a new build folder")
    if imports:
        import nu_import
        if (collection/"projects/nu-os").exists():raise FileExistsError("Use a new collection")
        for lib in ("sdk","studio","mobile","guard","portal","create","files"):
            if not (ROOT/lib).is_dir():raise ValueError("Missing OS source")
        files={name:digest(p) for name,p in listed(ROOT)}
        print("Verified source lock for",len(files),"files",flush=True)
        lock=collection/"records/nu-os/inputs.json"
        nu_import.commit(lock,files)
        nu_import.convert(ROOT,lock,collection,"nu-os")
    data=nu_project.compile_project(collection,"nu-os",out,edited=edited)
    # Source control metadata is kept out of all projects and is copied only
    # from the trusted SDK checkout for offline SDK manifest verification.
    for rel in SUPPORT:
        p=ROOT/rel
        if not p.is_file() or p.resolve()!=p:raise ValueError("Missing support file "+rel)
        dest=out/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists() or dest.resolve()!=dest:raise ValueError("Occupied support file")
        with p.open("rb") as src,dest.open("xb") as dst:shutil.copyfileobj(src,dst)
        if digest(dest)!=digest(p):raise IOError(rel)
    if imports:
        generated={rel:digest(p) for rel,p in listed(out)}
        if files!=generated:raise ValueError("Output tree changed")
    print(json.dumps(data),flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("collection",type=Path)
    ap.add_argument("out",type=Path)
    group=ap.add_mutually_exclusive_group()
    group.add_argument("--import-source",action="store_true")
    group.add_argument("--edited",action="store_true")
    args=ap.parse_args()
    stage(args.collection.absolute(),args.out.absolute(),args.import_source,edited=args.edited)
