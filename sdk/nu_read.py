"""Read one explicitly provided regular file into nu_ events. No VM filesystem calls."""
from __future__ import annotations
from pathlib import Path
import contextlib
import dataclasses
import hashlib
import io
import json
import os
import tempfile
import nu_file as files
import nu_language as nu

LIMITS={"info":files.MAX_SIZE,"lines":64<<20,"bytes":8<<20,"scalar":4099}
MAX_EVENTS=100000
MAX_OUTPUT=8<<20
WIDTH=128

@contextlib.contextmanager
def opened(file,mode):
    """Provide one immutable snapshot. Verify the whole input before the first event."""
    p=files.check_file(file)
    limit=LIMITS[mode]
    ext=files.extension(p)
    with p.open("rb") as f, contextlib.ExitStack() as stack:
        start=os.fstat(f.fileno())
        magic=f.read(8);f.seek(0)
        dest=None if mode=="info" else stack.enter_context(tempfile.SpooledTemporaryFile(max_size=1<<20,mode="w+b"))
        if ext in files.FAMILY or magic==files.MAGIC:
            if ext not in files.FAMILY and ext not in ("","bin"):raise ValueError("stored type does not match the filename")
            obj=files.decode(f,dest,max_size=limit,suffix=ext if ext in files.FAMILY else None)
        else:
            if start.st_size>limit:raise ValueError(f"{mode} mode accepts up to {limit} bytes")
            obj=files.describe(p.name,start.st_size,generic=True)
            count=0;sha=hashlib.sha256()
            while b:=f.read(files.CHUNK):
                count+=len(b)
                if count>obj.size:raise ValueError("file changed while reading")
                sha.update(b)
                if dest is not None:dest.write(b)
            if count!=obj.size:raise ValueError("file changed while reading")
            obj=dataclasses.replace(obj,sha256=sha.hexdigest())
        if start.st_mtime_ns!=os.fstat(f.fileno()).st_mtime_ns:raise ValueError("file changed while reading")
        if dest is not None:dest.seek(0)
        yield obj,dest

def bind(options,values):
    """Pass short UTF-8 data as typed constants, never as instructions."""
    result=dict(values)
    for pair in options:
        key,sep,path=pair.partition("=")
        if not sep or not path:raise ValueError("expected --read NAME=FILE")
        nu.arguments([key+"="])
        if key in result:raise ValueError("repeated input "+key)
        with opened(path,"scalar") as (_,stream):
            value=stream.read().decode("utf-8-sig")
            if "\0" in value or len(value.encode())>4096:raise ValueError("use read --mode lines or bytes for this file")
            result[key]=value
    return result

def records(stream,mode):
    if mode=="lines":
        with io.TextIOWrapper(stream,encoding="utf-8-sig",newline=None) as lines:
            while line:=lines.readline(4098):
                value=line.removesuffix("\n")
                size=len(value.encode())
                if size>4096 or "\0" in value:raise ValueError("expected UTF-8 lines up to 4096 bytes without NUL")
                yield (size,value)
    elif mode=="bytes":
        while block:=stream.read(WIDTH):
            yield (len(block),"",*block.ljust(WIDTH,b"\0"))

def read(blob,file,mode="info",*,expected=None):
    if mode not in ("info","lines","bytes"):raise ValueError("invalid input mode")
    machine=nu.Session(blob,budget=100000)
    with opened(file,mode) as (info,data):
        if expected is not None and info.sha256!=expected:raise ValueError("The input changed. Open the file again.")
        head=(info.kind,info.ext,info.size,info.sha256,info.original)
        yield machine.event(0,0,*head,0,"")
        n=0
        for n,fields in enumerate(records(data,mode),1):
            if n>MAX_EVENTS:raise ValueError("too many records")
            yield machine.event(1,n,*head,*fields)
        yield machine.event(2,n,*head,0,"")

def run(blob,file,mode="info"):
    total=0
    for result in read(blob,file,mode):
        if result:
            text=json.dumps(result,ensure_ascii=True,allow_nan=False)
            total+=len(text)+1
            if total>MAX_OUTPUT:raise ValueError("output exceeds 8 MiB")
            print(text)
