"""Lossless nu_ resources. Import, edit and emit data without running a codec.

This module reads and writes local streams only. No path, URL, shell expression,
or Python expression in a resource is ever evaluated.
"""
from __future__ import annotations
import base64
import binascii
import hashlib
import json
import re
import struct
import zlib

MAGIC = b"# @asset 1 "
PNG = b"\x89PNG\r\n\x1a\n"
PAGE = 12288
MAX_OUTPUT = 1 << 30
MAX_LINE = 512 << 10
TEXT = {".godot", ".import", ".tscn", ".tres", ".cfg", ".desktop", ".ini",
        ".meta", ".txt", ".uid", ".sfz", ".config", ".shadergraph", ".csv",
        ".tsv", ".md", ".strings", ".unity", ".asmdef", ".anim", ".mat",
        ".prefab", ".asset", ".controller", ".webmanifest", ".sha256",
        ".in", ".properties", ".sln", ".manifest", ".tres", ".conf"}
FAMILIES = {"png", "wave", "scene", "model", "text", "pixels", "bitmap",
            "vector", "sound", "font", "material", "bytes", "object", "motion"}
ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.@*/:+-]{0,255}\Z")
QUOTED = json.JSONDecoder()

def quote(s):
    return json.dumps(s, ensure_ascii=False)

def _numbers(body, count, bound):
    words = body.split()
    if len(words) != count or any(not re.fullmatch(r"[0-9]{1,10}", w) or int(w) > bound for w in words):
        raise ValueError(f"expected {count} unsigned values up to {bound}")
    return [int(w) for w in words]

def _name(s):
    if not re.fullmatch("[ -~]{4}", s):
        raise ValueError("chunk identifier must have four printable characters")
    return s.encode("ascii")

def _value(s):
    data = json.loads(s)
    if not isinstance(data, str):
        raise ValueError("expected a quoted string")
    return data.encode("utf8")

def _text(data, ext):
    txt = data.decode("utf8")
    if "\x00" in txt:
        raise ValueError("binary text")
    if txt.startswith("\ufeff"):
        yield "bom"
        txt = txt[1:]
    eol = None
    for hit in re.finditer(r"([^\r\n]*)(\r\n|\n|\r|\Z)", txt):
        line, ending = hit.groups()
        if not ending and not line:
            continue
        if eol != ending:
            yield "ending " + {"\r\n": "crlf", "\n": "lf", "\r": "cr", "": "none"}[ending]
            eol = ending
        if not line:
            yield "blank"
        elif line.startswith("[") and line.endswith("]") and ext in {".tscn", ".tres",".godot",".import",".ini",".cfg",".desktop"}:
            yield "section " + quote(line[1:-1])
        elif "=" in line and ID.fullmatch(line.partition("=")[0]):
            left, _, right = line.partition("=")
            yield "set " + left + " " + quote(right)
        else:
            yield "line " + quote(line)

def _pages(f, n):
    while n:
        b = f.read(min(PAGE, n))
        if not b:
            raise ValueError("incomplete resource")
        n -= len(b)
        yield "data " + base64.b64encode(b).decode("ascii")

def _png(f, size):
    f.seek(8)
    if size < 45:
        raise ValueError("short PNG")
    while f.tell() < size:
        nb, tag = struct.unpack(">I4s", f.read(8))
        if not re.fullmatch(rb"[A-Za-z]{4}", tag) or nb > size-f.tell()-4:
            raise ValueError("invalid PNG block")
        crc = zlib.crc32(tag)
        if tag == b"IHDR" and nb == 13:
            raw = f.read(13)
            crc = zlib.crc32(raw, crc)
            yield "canvas %d %d %d %d %d %d %d" % struct.unpack(">IIBBBBB", raw)
        elif tag == b"IEND" and not nb:
            yield "finish"
        else:
            yield "chunk %s %d" % (tag.decode("ascii"), nb)
            while nb:
                b = f.read(min(PAGE, nb))
                if not b:
                    raise ValueError("short chunk")
                crc = zlib.crc32(b, crc)
                nb -= len(b)
                if tag == b"PLTE" and len(b)%3 == 0:
                    yield "palette " + " ".join(b[i:i+3].hex() for i in range(0,len(b),3))
                else:
                    yield "data " + base64.b64encode(b).decode("ascii")
            yield "end"
        if f.read(4) != struct.pack(">I", crc):
            raise ValueError("PNG checksum mismatch")

def _blocks(f, size, wave):
    f.seek(12)
    yield ("riff " if wave else "glb ") + str(size)
    while f.tell() < size:
        if wave:
            tag, nb = struct.unpack("<4sI", f.read(8))
        else:
            nb, tag = struct.unpack("<I4s", f.read(8))
        if f.tell()+nb > size:
            raise ValueError("invalid block length")
        if wave and tag == b"fmt " and nb == 16:
            yield "format %d %d %d %d %d %d" % struct.unpack("<HHIIHH", f.read(16))
        elif not wave and tag == b"JSON" and nb < 65536:
            yield "model " + quote(f.read(nb).decode("utf8"))
        else:
            yield "block %s %d" % (tag.hex(), nb)
            yield from _pages(f, nb)
            yield "end"
        if wave and nb & 1 and f.tell() < size:
            yield "hex " + f.read(1).hex()

def import_stream(src, dst, suffix, *, opaque=False):
    """Create one editable .nu asset. Both streams are binary and seekable."""
    src.seek(0, 2)
    size = src.tell()
    if size > MAX_OUTPUT:
        raise ValueError("resource exceeds 1 GiB")
    src.seek(0)
    head = src.read(12)
    src.seek(0)
    ext = suffix.lower()
    family, rows = None, None
    if not opaque:
        if head.startswith(PNG):
            family, rows = "png", _png(src, size)
        elif size >= 12 and head == b"RIFF"+struct.pack("<I",size-8)+b"WAVE":
            family, rows = "wave", _blocks(src,size,True)
        elif size >= 12 and head == b"glTF"+struct.pack("<II",2,size):
            family, rows = "model", _blocks(src,size,False)
        elif ext in TEXT and size <= 4<<20:
            family = "scene" if ext in {".godot",".tscn",".tres",".import",".cfg",".ini",".desktop"} else "text"
            rows = _text(src.read(), ext)
    if rows is None:
        family = "bytes"
        for label, extensions in (("sound", ".mp3 .ogg .aif .m4a .wav .mid .flac .opus"),
                                  ("bitmap", ".png .jpg .jpeg .webp .ico .bmp .tga"),
                                  ("font", ".ttf .otf .woff .woff2 .ttc"),
                                  ("vector", ".svg"), ("object", ".fbx .obj .glb .gltf"),
                                  ("material", ".mat .res .asset"), ("motion", ".anim .controller")):
            if ext in extensions.split():
                family = label
                break
        rows = _pages(src,size)
    dst.write(MAGIC + family.encode("ascii") + b"\n")
    try:
        for row in rows:
            b = row.encode("utf8")+b"\n"
            if len(b)>MAX_LINE:
                raise ValueError("large literal")
            dst.write(b)
    except (ValueError, struct.error):
        if opaque:
            raise
        dst.seek(0)
        dst.truncate()
        return import_stream(src,dst,suffix,opaque=True)
    return family

def compile_stream(src, dst=None, *, limit=MAX_OUTPUT):
    """Compile and return family, size and digest. With no destination, verify only."""
    first = src.readline(128).rstrip(b"\r\n")
    family = first[len(MAGIC):].decode("ascii")
    if not first.startswith(MAGIC) or family not in FAMILIES:
        raise ValueError("expected a nu_ asset header")
    sha = hashlib.sha256()
    total = number = 0
    eol = b"\n"
    pending = expected = crc = None
    stage = "start"

    def write(data):
        nonlocal total
        total += len(data)
        if total > min(MAX_OUTPUT, limit):
            raise ValueError("asset output limit exceeded")
        sha.update(data)
        if dst is not None:
            dst.write(data)

    def chunk(tag, b):
        write(struct.pack(">I",len(b))+tag+b+struct.pack(">I",zlib.crc32(tag+b)))

    if family == "png":
        write(PNG)
    number = 1
    try:
        while raw := src.readline(MAX_LINE + 1):
            number += 1
            if len(raw) > MAX_LINE:
                raise ValueError("instruction too large")
            line = raw.decode("utf8").strip()
            if not line or line.startswith("#"):
                continue
            op, _, arg = line.partition(" ")
            if stage == "done":
                raise ValueError("data after finish")
            if pending is not None and op not in ("data","hex","palette","end","utf8"):
                raise ValueError("block expects data or end")
            if op in ("data","hex","palette","utf8"):
                if family == "png" and pending is None:
                    raise ValueError("expected a PNG chunk")
                if op == "data":
                    b = base64.b64decode(arg, validate=True)
                elif op == "utf8":
                    b = _value(arg)
                else:
                    b = bytes.fromhex(arg)
                    if op == "palette" and len(b)%3:
                        raise ValueError("expected RGB triples")
                if pending is not None:
                    if len(b)>pending:
                        raise ValueError("too much block data")
                    pending -= len(b)
                    if crc is not None:
                        crc = zlib.crc32(b,crc)
                write(b)
            elif op == "end" and not arg:
                if pending != 0:
                    raise ValueError("incomplete block")
                if crc is not None:
                    write(struct.pack(">I",crc))
                pending = crc = None
            elif family == "png":
                if op == "canvas" and stage == "start":
                    values = _numbers(arg,7,0x7fffffff)
                    if not min(values[:2]):
                        raise ValueError("empty canvas")
                    chunk(b"IHDR",struct.pack(">IIBBBBB",*values))
                    stage = "body"
                elif op == "chunk" and stage == "body":
                    tag, _, count = arg.partition(" ")
                    if not re.fullmatch("[A-Za-z]{4}",tag) or tag in ("IEND","IHDR"):
                        raise ValueError("invalid chunk type")
                    pending, = _numbers(count,1,MAX_OUTPUT)
                    write(struct.pack(">I",pending)+_name(tag))
                    crc = zlib.crc32(_name(tag))
                elif op == "finish" and not arg and stage == "body":
                    chunk(b"IEND",b"")
                    stage = "done"
                else:
                    raise ValueError("unexpected PNG operation")
            elif family in ("wave","model"):
                wave = family=="wave"
                if op == ("riff" if wave else "glb") and stage == "start" and not total:
                    expected, = _numbers(arg,1,MAX_OUTPUT)
                    if expected<12:
                        raise ValueError("invalid container size")
                    write(b"RIFF"+struct.pack("<I",expected-8)+b"WAVE" if wave else b"glTF"+struct.pack("<II",2,expected))
                    stage = "body"
                elif op == "format" and wave and stage == "body":
                    write(b"fmt "+struct.pack("<IHHIIHH",16,*_numbers(arg,6,0xffffffff)))
                elif op == "model" and not wave and stage == "body":
                    data = _value(arg)
                    write(struct.pack("<I",len(data))+b"JSON"+data)
                elif op == "block" and stage == "body":
                    tag, _, count = arg.partition(" ")
                    if not re.fullmatch("[0-9a-fA-F]{8}",tag):
                        raise ValueError("invalid block identifier")
                    pending, = _numbers(count,1,MAX_OUTPUT)
                    code, size = bytes.fromhex(tag), struct.pack("<I",pending)
                    write(code+size if wave else size+code)
                else:
                    raise ValueError("unexpected container operation")
            elif family in ("text","scene"):
                if op == "ending" and arg in {"lf","cr","crlf","none"}:
                    eol = {"lf":b"\n","cr":b"\r","crlf":b"\r\n","none":b""}[arg]
                elif op == "bom" and not arg and not total:
                    write(b"\xef\xbb\xbf")
                elif op == "blank" and not arg:
                    write(eol)
                elif op == "line":
                    write(_value(arg)+eol)
                elif op == "section":
                    write(b"["+_value(arg)+b"]"+eol)
                elif op == "set":
                    k, _, value = arg.partition(" ")
                    if not ID.fullmatch(k):
                        raise ValueError("invalid setting")
                    write(k.encode("ascii")+b"="+_value(value)+eol)
                else:
                    raise ValueError("unknown text operation")
            else:
                raise ValueError("unknown resource instruction")
    except (binascii.Error, ValueError, UnicodeError, struct.error, OverflowError, RecursionError) as e:
        raise ValueError(f"asset line {number}: {e}") from e
    if pending is not None or family=="png" and stage!="done" or family in ("wave","model") and total!=expected:
        raise ValueError("incomplete asset")
    return family,total,sha.hexdigest()
