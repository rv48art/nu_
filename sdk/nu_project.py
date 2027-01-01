"""Rebuild editable nu_ collections without loading any plugin or running target code."""
from __future__ import annotations
from pathlib import Path
import contextlib
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import nu_asset
import nu_unit

DIGEST=re.compile("[0-9a-f]{64}")
BLOCKED=re.compile(r"(?i:con|prn|aux|nul|conin\$|conout\$|com[0-9¹²³]|lpt[0-9¹²³])")
def relative(name):
    if not isinstance(name,str) or len(name)>1024 or not name or re.search(r'[\\:*?"<>|\x00-\x1f]',name):
        raise ValueError("invalid project path")
    parts=name.split("/")
    for index,segment in enumerate(parts):
        if segment==".config" and parts[:index] in (["overlay","etc","skel"],["source","overlay","etc","skel"]):continue
        if not segment or segment[-1] in ". " or segment[0]=="." or len(segment)>255 or BLOCKED.fullmatch(segment.split(".")[0].rstrip()):
            raise ValueError("reserved project path")
    return name

def regular(path,maximum):
    st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size>maximum or path.resolve()!=path:
        raise ValueError("invalid or oversized project input "+path.name)
    return path

def object_hook(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate key")
        out[k]=v
    return out

def load(folder,name):
    if not re.fullmatch("[a-z0-9_-]{1,63}",name):raise ValueError("invalid project name")
    path=folder/"projects"/name/"project.json"
    data=json.loads(regular(path,64<<20).read_bytes(),object_pairs_hook=object_hook)
    if data["version"]!=1 or data["name"]!=name or len(data["assets"])+len(data["units"])>100000:
        raise ValueError("invalid nu_ project index")
    paths=set();total=0
    for cat in ("assets","units"):
        for rel,line in data[cat].items():
            key=relative(rel).casefold()
            if key in paths:raise ValueError("duplicate engine path")
            paths.add(key)
            if not isinstance(line,list) or len(line)!=(3 if cat=="assets" else 5):raise ValueError("invalid row")
            digest,size,typ=line[:3]
            if not DIGEST.fullmatch(digest) or type(size)!=int or not 0<=size<=nu_asset.MAX_OUTPUT:
                raise ValueError("invalid digest or length")
            if cat=="units":
                if typ not in nu_unit.TARGETS|{"nu"} or not relative(line[3]).endswith(".nu"):
                    raise ValueError("invalid unit")
            elif typ not in nu_asset.FAMILIES:raise ValueError("invalid resource type")
            total+=size
    if total>64<<30:raise ValueError("project exceeds 64 GiB")
    return data

def source_for(folder,name,row,asset):
    if asset:
        digest=row[0]
        return regular(folder/"resources"/digest[:2]/(digest+".nu"),2<<30)
    return regular(folder/"projects"/name/relative(row[3]),nu_unit.MAX_INPUT)

def emit_program(stream,typ):
    data=stream.read(nu_unit.MAX_INPUT+1)
    if len(data)>nu_unit.MAX_INPUT:raise ValueError("program too large")
    if typ=="nu":return data
    if not data.startswith(nu_unit.MAGIC) or data[:256].split(b"\n",1)[0].split()[3:4]!=[typ.encode("ascii")]:
        raise ValueError("wrong engine target")
    return nu_unit.emit(data)

def one(source,destination=None):
    """Compile or verify one engine unit or resource. Never invoke a compiler on its output."""
    from nu_file import check_file,output_file
    with check_file(source).open("rb") as f:
        header=f.readline(256);f.seek(0)
        if header.startswith(nu_asset.MAGIC):
            with output_file(destination) if destination is not None else contextlib.nullcontext() as out:
                return nu_asset.compile_stream(f,out)
        if not header.startswith(nu_unit.MAGIC):raise ValueError("expected @asset or @unit")
        data=nu_unit.emit(f.read(nu_unit.MAX_INPUT+1))
        target=header[len(nu_unit.MAGIC):].decode("ascii").split()[0]
        if destination is not None:
            with output_file(destination) as out:out.write(data)
        return target,len(data),hashlib.sha256(data).hexdigest()

def compile_project(folder,name,destination=None,*,edited=False,cache=None):
    """With a new destination, write a source tree. With no destination, verify in memory."""
    folder=Path(folder).resolve(strict=True)
    obj=load(folder,name)
    cache=set() if cache is None else cache
    root=None
    if destination is not None:
        dest=Path(destination).absolute()
        if os.path.lexists(dest) or dest.parent.resolve()!=dest.parent or not dest.parent.is_dir():
            raise ValueError("choose a new output directory under an existing local folder")
        if folder in dest.parents and dest.relative_to(folder).parts[0] in ("projects","resources"):
            raise ValueError("build outside the collection source tree")
        root=Path(tempfile.mkdtemp(prefix="nu-build-",dir=dest.parent))
    total=changes=verified=0
    try:
        for category in ("units","assets"):
            is_asset=category=="assets"
            for rel,row in obj[category].items():
                sha,size,kind=row[:3]
                if not edited and root is None and is_asset and (folder,sha,size,kind) in cache:
                    total+=size;verified+=1;continue
                try:
                    src=source_for(folder,name,row,is_asset)
                    if root:
                        target=root/rel
                        target.parent.mkdir(parents=True,exist_ok=True)
                        if target.parent.resolve()!=target.parent:raise ValueError("unexpected link")
                    else:target=None
                    with src.open("rb",buffering=262144) as inp, target.open("xb") if target else contextlib.nullcontext() as out:
                        if is_asset:
                            actual,count,digest=nu_asset.compile_stream(inp,out,limit=nu_asset.MAX_OUTPUT if edited else size)
                            if actual!=kind:raise ValueError("resource type changed")
                        else:
                            data=emit_program(inp,kind)
                            digest=hashlib.sha256(data).hexdigest()
                            count=len(data)
                            if out is not None:out.write(data)
                    if digest!=sha or count!=size:
                        changes+=1
                        if not edited:raise ValueError("differs from import. Review edits and pass --edited if intended")
                    else:verified+=1
                    if is_asset and not edited:cache.add((folder,sha,size,kind))
                    total+=count
                    if total>64<<30:raise ValueError("project exceeds 64 GiB")
                except (ValueError,OSError) as exc:
                    raise ValueError(name+"/"+rel+" · "+str(exc)) from exc
        if root:
            if os.path.lexists(dest):raise FileExistsError("destination appeared during build")
            root.rename(dest);root=None
        return dict(project=name,units=len(obj["units"]),assets=len(obj["assets"]),bytes=total,verified=verified,changed=changes)
    finally:
        if root is not None:shutil.rmtree(root)

def cli(args):
    import argparse
    parser=argparse.ArgumentParser(prog="nu_ project",description=__doc__)
    parser.add_argument("collection",type=Path)
    parser.add_argument("project",help="project id, or all to verify the complete collection")
    parser.add_argument("destination",type=Path,nargs="?",help="a fresh directory for generated files")
    parser.add_argument("--edited",action="store_true",help="build intentional edits and report their count")
    a=parser.parse_args(args)
    if a.project=="all":
        if a.destination is not None:parser.error("select one project to generate a target tree")
        names=sorted(p.parent.name for p in (a.collection/"projects").glob("*/project.json"))
        if not names:raise ValueError("empty collection")
    else:names=[a.project]
    cache=set()
    for name in names:
        print(json.dumps(compile_project(a.collection,name,a.destination,edited=a.edited,cache=cache)),flush=True)
