"""nu_ Files v1. A lossless, bounded, streaming format for personal media and programs.

This codec never starts programs, contacts a server or opens an embedded path.
The two SHA-256 checks detect damage. They do not authenticate the publisher.
"""
from __future__ import annotations
import argparse
import contextlib
import dataclasses
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import tempfile
import unicodedata
import zlib

TABLE = Path(__file__).resolve().with_name("Files")
MAGIC = b"nu_F\r\n\x1a\x01"
HEADER = struct.Struct(">8sBBBBHHQ")
FRAME = struct.Struct(">BI")
CHUNK = 262144
MAX_SIZE = 8 << 30
MAX_TITLE = 200
EXT, SUFFIX, LABEL, FAMILY = {}, {}, {}, {}
for row in (TABLE/"types.tsv").read_text("utf8").splitlines():
    number, suffix, label, values = row.split("\t")
    code = int(number)
    SUFFIX[code] = suffix
    LABEL[code] = label
    FAMILY[suffix] = code
    for ext in values.split():
        if not re.fullmatch("[a-z0-9]{1,16}", ext) or ext in EXT:
            raise ValueError("invalid built-in extension table")
        EXT[ext] = code
PROGRAM = 4

def extension(name):
    """Only final ASCII extensions from the built-in type list are recognized."""
    base = str(name).replace("\\","/").rsplit("/",1)[-1]
    return base.rpartition(".")[2].lower() if "." in base else ""

def safe_title(name):
    # No invisible controls, bidi overrides, drive paths, deceptive extensions or Windows devices.
    name = unicodedata.normalize("NFC",str(name))
    s = "".join(c if (c in " _-()+,[]&'" or unicodedata.category(c)[0] in "LMN") else "_" for c in name)
    s = s.strip()[:96]
    while len(s.encode("utf8"))>MAX_TITLE:
        s = s[:-1]
    s = s.strip()
    if not s or re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])",s):
        return "Untitled"
    return s

def decision(kind, target=0, verified=True, supported=True):
    """Run the exact signed-in-app policy shared with Android."""
    import nu_language as nu
    args = {"kind":int(kind),"target":int(target),"verified":int(verified),"supported":int(supported)}
    out = nu.execute(nu.compile_text((TABLE/"Export.nu").read_text("utf8"),args))
    if len(out)!=1 or out[0] not in range(4):
        raise ValueError("export policy unavailable")
    return int(out[0])

@dataclasses.dataclass(frozen=True)
class Info:
    kind: int
    title: str
    ext: str
    size: int
    sha256: str = ""
    encoded_size: int = 0

    @property
    def suffix(self):
        return SUFFIX[self.kind]

    @property
    def original(self):
        return self.title+"."+self.ext

    @property
    def filename(self):
        return self.title+"."+self.suffix

    @property
    def label(self):
        return LABEL[self.kind]

def describe(name, size, *, generic=False):
    if not 0 <= size <= MAX_SIZE:
        raise ValueError("The maximum original size is 8 GiB.")
    base = str(name).replace("\\","/").rsplit("/",1)[-1]
    ext = extension(base)
    if ext in FAMILY:
        raise ValueError("Open the nu_ file to verify or export it.")
    if ext not in EXT:
        if not generic:
            raise ValueError("Unknown format. Use binary import to restore it as .bin.")
        ext = "bin"
    return Info(EXT[ext],safe_title(base.rsplit(".",1)[0]),ext,size)

def _take(src, n):
    b = src.read(n)
    if len(b)!=n:
        raise ValueError("Incomplete file. The last block or trailer is missing.")
    return b

def _deflate(data):
    return zlib.compress(data,3)

def _inflate(data,n):
    try:
        reader=zlib.decompressobj()
        block=reader.decompress(data,n+1)
        if len(block)!=n or not reader.eof or reader.unconsumed_tail or reader.unused_data:
            raise ValueError("An encoded block has the wrong length.")
        return block
    except zlib.error as e:
        raise ValueError("Damaged compressed block.") from e

def _progress(cb,n,size):
    if cb is not None and cb(n,size) is False:
        raise InterruptedError("Cancelled.")

def encode(src, dst, name, size, *, progress=None, generic=False):
    info=describe(name,size,generic=generic)
    ext=info.ext.encode("ascii")
    title=info.title.encode("utf8")
    sha,content=hashlib.sha256(),hashlib.sha256()
    done=count=0
    def send(data):
        nonlocal count
        dst.write(data)
        count+=len(data)
        sha.update(data)
    send(HEADER.pack(MAGIC,info.kind,0,len(ext),0,len(title),18,size))
    send(ext)
    send(title)
    _progress(progress,0,size)
    while done<size:
        raw=_take(src,min(CHUNK,size-done))
        content.update(raw)
        packed=_deflate(raw)
        mode=1 if len(packed)<len(raw) else 0
        data=packed if mode else raw
        send(FRAME.pack(mode,len(data)))
        send(data)
        done+=len(raw)
        _progress(progress,done,size)
    if src.read(1):
        raise ValueError("The selected file changed while reading it.")
    send(content.digest())
    dst.write(sha.digest())
    return dataclasses.replace(info,sha256=content.hexdigest(),encoded_size=count+32)

def decode(src, dst=None, *, suffix=None, progress=None, max_size=MAX_SIZE):
    """Decode to a private, disposable stream. Publish only after returning successfully."""
    sha,content=hashlib.sha256(),hashlib.sha256()
    count=0
    def take(n):
        nonlocal count
        b=_take(src,n)
        count+=len(b)
        sha.update(b)
        return b
    magic,kind,flags,elen,reserved,tlen,bits,size=HEADER.unpack(take(HEADER.size))
    if magic!=MAGIC or flags or reserved or bits!=18 or kind not in SUFFIX:
        raise ValueError("Unrecognised nu_ format or version.")
    if size>min(max_size,MAX_SIZE) or not (1<=elen<=16 and 1<=tlen<=MAX_TITLE):
        raise ValueError("Invalid size or local storage limit exceeded.")
    ext=take(elen).decode("ascii")
    title=take(tlen).decode("utf8")
    if EXT.get(ext)!=kind or safe_title(title)!=title:
        raise ValueError("Invalid name or mismatched content type.")
    if suffix is not None and suffix.lower().lstrip(".")!=SUFFIX[kind]:
        raise ValueError("The filename and nu_ type disagree.")
    _progress(progress,0,size)
    done=0
    while done<size:
        expected=min(CHUNK,size-done)
        mode,n=FRAME.unpack(take(FRAME.size))
        if mode==0 and n==expected:
            raw=take(n)
        elif mode==1 and 0<n<expected:
            raw=_inflate(take(n),expected)
        else:
            raise ValueError("Unknown block type or invalid length.")
        content.update(raw)
        if dst is not None:
            dst.write(raw)
        done+=len(raw)
        _progress(progress,done,size)
    if not hmac.compare_digest(take(32),content.digest()):
        raise ValueError("The original content did not pass its checksum.")
    if not hmac.compare_digest(_take(src,32),sha.digest()) or src.read(1):
        raise ValueError("The file is damaged or contains extra data.")
    return Info(kind,title,ext,size,content.hexdigest(),count+32)

def check_file(path):
    path=Path(path)
    if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Please select a regular local file.")
    return path

def verify(path, **kw):
    p=check_file(path)
    with p.open("rb") as f:
        return decode(f,suffix=p.suffix,**kw)

@contextlib.contextmanager
def output_file(path):
    """Exclusive publication. Never truncate an existing document, even on failure."""
    path=Path(path)
    if os.path.lexists(path):
        raise FileExistsError("Choose a new file name. This one already exists.")
    fd,tmp=tempfile.mkstemp(prefix=".nu-write-",suffix=".part",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as out:
            yield out
            out.flush()
            os.fsync(out.fileno())
        if os.name=="nt":
            os.rename(tmp,path)
        else:
            try:
                os.link(tmp,path)
            except FileExistsError:
                raise
            except OSError:
                # Removable volumes may not support links.
                with open(tmp,"rb") as src, open(path,"xb") as dst:
                    try:
                        shutil.copyfileobj(src,dst,CHUNK)
                        dst.flush()
                        os.fsync(dst.fileno())
                    except BaseException:
                        path.unlink(missing_ok=True)
                        raise
    finally:
        Path(tmp).unlink(missing_ok=True)

def pack(path, target, *, progress=None, generic=False):
    path=check_file(path)
    size=path.stat().st_size
    info=describe(path.name,size,generic=generic)
    target=Path(target)
    if target.is_dir():
        target/=info.filename
    if extension(target.name)!=info.suffix:
        raise ValueError("Use ."+info.suffix+" for this file type.")
    with path.open("rb") as src, output_file(target) as dst:
        result=encode(src,dst,path.name,size,progress=progress,generic=generic)
    return result

def restore(path, target, *, allow_program=False, progress=None):
    path=check_file(path)
    target=Path(target)
    # Verify a first time before choosing a name or permitting a program export.
    info=verify(path,progress=progress)
    policy=decision(info.kind)
    if policy==3 and not allow_program:
        raise ValueError("Program export requires explicit confirmation. No program will run.")
    if policy not in (1,3):
        raise ValueError("This file cannot be exported.")
    if target.is_dir():
        target/=info.original
    if extension(target.name)!=info.ext:
        raise ValueError("Use ."+info.ext+" for the original.")
    with path.open("rb") as src, output_file(target) as dst:
        result=decode(src,dst,suffix=path.suffix,progress=progress)
        if result!=info:
            raise ValueError("The nu_ file changed after verification.")
    return result

def cli(args):
    p=argparse.ArgumentParser(prog="nu_ file",description=__doc__)
    cmd=p.add_subparsers(dest="action",required=True)
    for name in ("encode","verify","decode"):
        sub=cmd.add_parser(name)
        sub.add_argument("source",type=Path)
        if name!="verify":
            sub.add_argument("destination",type=Path)
        if name=="encode":
            sub.add_argument("--binary",action="store_true",help="store unknown data as .bin")
        if name=="decode":
            sub.add_argument("--allow-program",action="store_true",help="restore a trusted program without starting it")
    a=p.parse_args(args)
    if a.action=="encode":
        result=pack(a.source,a.destination,generic=a.binary)
    elif a.action=="verify":
        result=verify(a.source)
    else:
        result=restore(a.source,a.destination,allow_program=a.allow_program)
    print(json.dumps(dataclasses.asdict(result)|{"format":result.suffix,"original":result.original},ensure_ascii=False,indent=2))

if __name__=="__main__":
    try:
        cli(None)
    except (OSError,ValueError) as e:
        raise SystemExit(str(e))
