"""Local read-only viewers and bounded converters for nu_ Files."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import math
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QSize, Qt, QRect
from PySide6.QtGui import QImage, QImageReader, QPainter, QColor
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path[:0]=[str(BASE/"sdk"),str(BASE/"tools")]
import nu_file as codec

TEXT=frozenset("""nu txt csv md tsv toml yaml yml json xml svg gltf obj tres sfz vtt srt webmanifest
xhtml tex ini cfg conf log rst ndjson jsonl diff patch properties ipynb plist mdx markdown
py js mjs cjs html htm css c h cpp hpp java kt kts cs gd gdshader ts tsx jsx rs swift lua
ps1 sh bat cmd godot tscn rb php sql dart go scala tsql gradle csproj gdshaderinc bash zsh fish vb vbs smali""".split())
PICTURE=set("png jpg jpeg bmp tif tiff gif ico webp tga cur icns".split())
OFFICE=set("docx xlsx pptx odt ods odp epub".split())
ARCHIVE={"zip","apk","aab","apks","jar","msix"}
AUDIO=set("wav wave mp3 flac aac m4a ogg oga opus mid midi aif aiff amr caf wma".split())
VIDEO=set("mp4 m4v mov webm mkv avi mpg mpeg 3gp 3gpp ogv wmv".split())
MAX_TEXT=2<<20
MAX_ARCHIVE=256<<20
MAX_ENTRIES=1500
MAX_PIXELS=40_000_000
IMAGE_WRITERS={"png","jpg","bmp","webp"}
ENGINE_EXT={"godot":"gd","csharp":"cs","shader":"gdshader","cplusplus":"cpp","python":"py",
            "javascript":"js","typescript":"ts","kotlin":"kt","powershell":"ps1","shell":"sh",
            "java":"java","swift":"swift","cpp":"cpp","tsx":"tsx","rust":"rs","aidl":"aidl",
            "c":"c","json":"json","html":"html","css":"css","xml":"xml","lua":"lua"}
ASSET_EXT={"png":"png","wave":"wav","model":"glb","text":"txt","scene":"txt"}
CODECS={
 "wav":["-map","0:a:0","-vn","-c:a","pcm_s16le"],
 "flac":["-map","0:a:0","-vn","-c:a","flac"],
 "mp3":["-map","0:a:0","-vn","-c:a","libmp3lame","-q:a","2"],
 "ogg":["-map","0:a:0","-vn","-c:a","libvorbis","-q:a","5"],
 "mp4":["-map","0:v:0","-map","0:a:0?","-vf","pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart"],
 "webm":["-map","0:v:0","-map","0:a:0?","-c:v","libvpx-vp9","-deadline","good","-cpu-used","4","-crf","32",
         "-b:v","0","-c:a","libopus","-b:a","128k"],
}
FLAGS=0x08000000 if sys.platform=="win32" else 0
FFMPEG_SHA="3256173f3f8bffd7df12227c68adf68025edb1832273a9530688a7bb1ed8edec"
ALLOWED_DEMUX="aac,ac3,aiff,amr,ape,asf,avi,caf,flac,flv,matroska,webm,mov,mp4,m4a,3gp,3g2,mj2,mp3,mpeg,mpegts,ogg,wav,wv"
DOC={"xlsx":r"xl/(?:sharedStrings|worksheets/sheet[0-9]+)\.xml","docx":r"word/document\.xml",
     "pptx":r"ppt/slides/slide[0-9]+\.xml","epub":r".+\.x?html"}
@dataclass
class View:
    title:str
    body:str=""
    image:QImage|None=None
    pages:int=1
    page:int=0
    kind:str="text"

def bytes_label(n):
    v=float(n)
    for unit in ["B","KiB","MiB","GiB"]:
        if v<1024 or unit=="GiB":
            return f"{int(v)} B" if unit=="B" else f"{v:.1f} {unit}"
        v/=1024

def clean(value):
    return "".join(c if c in "\t\r\n" or unicodedata.category(c) not in ("Cf","Cc") else "�" for c in value)

def hexadecimal(path,page=0):
    pages=max(1,(path.stat().st_size+1023)//1024)
    if not 0<=page<pages:raise ValueError("Page out of range")
    with path.open("rb") as f:
        f.seek(page*1024);data=f.read(1024)
    rows=[]
    for i in range(0,len(data),12):
        b=data[i:i+12]
        text="".join(chr(c) if 32<=c<127 else "·" for c in b)
        rows.append(f"{page*1024+i:08X}   {b.hex(' ').upper():35s}   {text}")
    return View("Byte view","\n".join(rows) or "Empty file",pages=pages,page=page,kind="hex")

def archive_view(path,ext):
    if path.stat().st_size>MAX_ARCHIVE:return hexadecimal(path)
    with zipfile.ZipFile(path) as z:
        listing=[];words=[];total=len(z.infolist());budget=4<<20
        for item in z.infolist()[:MAX_ENTRIES]:
            name=item.filename
            if len(name)>500:continue
            listing.append(f"{bytes_label(item.file_size):>11}   {clean(name)}")
            if ext not in OFFICE or not re.fullmatch(DOC.get(ext,"content[.]xml"),name):continue
            if item.flag_bits&1 or item.file_size>budget or item.file_size<1:continue
            if item.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):continue
            try:
                with z.open(item) as f:data=f.read(budget+1)
                budget-=len(data)
                if budget<0:break
                if b"\x00" in data or b"<!DOCTYPE" in data or b"<!ENTITY" in data:continue
                doc=ET.fromstring(data)
                text=[]
                for node in doc.iter():
                    tag=node.tag.rsplit("}",1)[-1]
                    if tag in ("p","h","row","si","br","table-row"):text.append("\n")
                    if node.text and node.text.strip() and tag not in ("script","style"):
                        text.append(node.text.strip()+" ")
                if text:words.append("".join(text).strip())
            except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,ET.ParseError):continue
    if words:
        return View("Document text",clean("\n\n".join(words))[:MAX_TEXT])
    if total>MAX_ENTRIES:listing.append("Showing the first 1,500 entries.")
    return View(f"Archive  /  {total:,} entries","\n".join(listing) or "Empty archive")

def text_view(path,ext):
    with path.open("rb") as f:
        data=f.read(MAX_TEXT+1)
    limited=len(data)>MAX_TEXT;data=data[:MAX_TEXT]
    encoding="utf-16" if data.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig"
    if encoding!="utf-16" and b"\0" in data:return hexadecimal(path)
    try:body=data.decode(encoding,"strict")
    except UnicodeError:
        if ext not in TEXT:return hexadecimal(path)
        body=data.decode(encoding,"replace")
    if limited:body+="\n\n[First 2 MiB shown]"
    return View("Text",clean(body) or "Empty file")

def picture(path,ext,preview=True):
    typ={"jpg":"jpeg","tif":"tiff"}.get(ext,ext)
    if typ not in PICTURE:raise ValueError("No picture reader for this extension")
    reader=QImageReader(str(path),typ.encode("ascii"))
    reader.setAutoDetectImageFormat(False);reader.setAutoTransform(True)
    size=reader.size()
    if not size.isValid() or max(size.width(),size.height())>32768 or size.width()*size.height()>MAX_PIXELS:
        raise ValueError("Unsupported image or larger than 40 megapixels")
    if preview and max(size.width(),size.height())>1800:
        reader.setScaledSize(size.scaled(QSize(1800,1800),Qt.AspectRatioMode.KeepAspectRatio))
    img=reader.read()
    if img.isNull():raise ValueError("Could not decode this picture")
    return View(f"{size.width():,} × {size.height():,} px",image=img,kind="image")

def pdf(path,page=0):
    if not 0<=page<1000000:raise ValueError("Invalid page")
    path=path.resolve(strict=True)
    if os.name=="nt":
        process=subprocess.run([sys.executable,"-IB",str(HERE/"file_pdf.py"),str(path),str(page)],
                           creationflags=FLAGS,stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           stdout=subprocess.PIPE,timeout=18,check=True)
        raw=process.stdout
        count,width,height=struct.unpack(">III",raw[:12])
        if not 1<=count<=1_000_000 or not 1<=width<=1602 or not 1<=height<=2050 or len(raw)!=12+width*height*3:
            raise ValueError("Unsupported PDF page")
        img=QImage(raw[12:],width,height,width*3,QImage.Format.Format_RGB888).copy()
    else:
        env={"PATH":"/usr/bin:/bin","LANG":"C","LC_ALL":"C"}
        opt=dict(stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL,env=env,timeout=18,check=True)
        report=subprocess.run(["/usr/bin/pdfinfo",str(path)],**opt).stdout
        count=int(re.search(rb"(?m)^Pages:\s*(\d{1,7})",report)[1])
        raw=subprocess.run(["/usr/bin/pdftoppm","-f",str(page+1),"-l",str(page+1),"-scale-to","1700","-singlefile","-png",str(path)],**opt).stdout
        img=QImage.fromData(raw,b"png")
    if img.isNull():raise ValueError("Cannot render this page")
    return View("PDF",image=img,kind="pdf",pages=count,page=page)

def media_program():
    if os.name!="nt":return Path("/usr/bin/ffmpeg")
    p=BASE/"media/ffmpeg.exe"
    if not p.exists() or p.is_symlink() or p.resolve()!=p:raise ValueError("Media tools unavailable")
    with p.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    if digest!=FFMPEG_SHA:raise ValueError("The media tool has changed. Reinstall nu_ Files.")
    return p

def video_poster(src):
    # Decode a bounded first frame. No audio, remote protocols, playlists or auto-play.
    try:
        args=[str(media_program()),"-nostdin","-hide_banner","-loglevel","error",
              "-max_alloc","268435456","-protocol_whitelist","file","-format_whitelist",ALLOWED_DEMUX,
              "-threads","2","-i",str(src.resolve(strict=True)),"-map","0:v:0","-an","-sn","-dn","-frames:v","1",
              "-vf","scale=800:450:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=800:450:(ow-iw)/2:(oh-ih)/2",
              "-threads","1","-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
        data=subprocess.run(args,stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,stdout=subprocess.PIPE,
                            timeout=8,creationflags=FLAGS,check=True).stdout
        if len(data)==800*450*3:
            return QImage(data,800,450,2400,QImage.Format.Format_RGB888).copy()
    except (ValueError,OSError,subprocess.SubprocessError):
        pass
    return None

def media_convert(src,dest,ext,progress):
    ff=media_program()
    path=src.resolve(strict=True)
    args=[str(ff),"-nostdin","-hide_banner","-loglevel","error","-nostats","-n",
          "-max_alloc","268435456","-protocol_whitelist","file","-format_whitelist",ALLOWED_DEMUX,
          "-threads","2","-i",str(path),"-map_metadata","-1","-map_chapters","-1",*CODECS[ext],"-threads","2",str(dest)]
    proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=FLAGS)
    try:
        while proc.poll() is None:
            try:proc.wait(.2)
            except subprocess.TimeoutExpired:pass
            codec._progress(progress,0,0)
            if dest.exists() and (dest.stat().st_size>codec.MAX_SIZE or shutil.disk_usage(dest.parent).free<64<<20):
                raise ValueError("Insufficient space or output exceeds 8 GiB")
        if proc.returncode or not dest.is_file() or dest.stat().st_size==0:
            raise ValueError("This file has no compatible track for the selected conversion.")
    finally:
        if proc.poll() is None:proc.kill();proc.wait()

class Document:
    def __init__(self,path,progress=None):
        self.cache=tempfile.TemporaryDirectory(prefix="nu-read-")
        self.base=Path(self.cache.name)
        self.path=codec.check_file(path).absolute()
        ext=codec.extension(self.path)
        with self.path.open("rb") as f:
            head=f.read(8);f.seek(0)
            self.encoded=ext in codec.FAMILY
            if self.encoded or head==codec.MAGIC:
                if not self.encoded and ext not in ("","bin"):raise ValueError("This filename does not match the stored type.")
                remaining=max(0,shutil.disk_usage(self.base).free-(64<<20))
                self.source=self.base/"content.bin"
                with self.source.open("xb") as dst:
                    self.info=codec.decode(f,dst,suffix=ext if self.encoded else None,max_size=remaining,progress=progress)
                self.encoded=True
            else:
                self.source=self.path
                size=self.path.stat().st_size
                self.info=codec.describe(self.path.name,size,generic=True)
                digest=hashlib.sha256();n=0
                while data:=f.read(262144):
                    n+=len(data);digest.update(data)
                    codec._progress(progress,n,size)
                if size!=n:raise ValueError("File changed while opening")
                self.info=codec.dataclasses.replace(self.info,sha256=digest.hexdigest())
        # No executable extension is attached to decoded programs.
        if self.encoded and self.info.kind in (1,2,3) or self.encoded and self.info.ext=="pdf":
            other=self.base/("preview."+self.info.ext)
            self.source.rename(other);self.source=other
        self.build_ext=""
        if self.info.ext=="nu":
            with self.source.open("rb") as f:header=f.readline(200).split()
            if header[:3]==[b"#",b"@unit",b"1"] and len(header)>3:
                self.build_ext=ENGINE_EXT.get(header[3].decode("ascii","ignore"),"")
            elif header[:3]==[b"#",b"@asset",b"1"] and len(header)>3:
                self.build_ext=ASSET_EXT.get(header[3].decode("ascii","ignore"),"bin")
            else:self.build_ext="nub"
    def close(self):
        self.cache.cleanup()
    def read(self,page=0):
        ext=self.info.ext;p=self.source
        try:
            if ext=="pdf":return pdf(p,page)
            if ext in PICTURE:return picture(p,ext)
            if ext in AUDIO|VIDEO:return View("Audio" if ext in AUDIO else "Video",kind="media",image=video_poster(p) if ext in VIDEO else None)
            if ext in ARCHIVE|OFFICE:return archive_view(p,ext)
            if page:return hexadecimal(p,page)
            return text_view(p,ext)
        except (OSError,ValueError,IndexError,RuntimeError,zipfile.BadZipFile,subprocess.SubprocessError,TypeError,struct.error):
            v=hexadecimal(p,page)
            v.title="Preview unavailable  /  "+v.title
            return v
    def targets(self):
        i=self.info
        out={}
        if i.ext in PICTURE:out.update({e:1 for e in ("png","jpg","webp","bmp")})
        if i.ext in AUDIO|VIDEO:out.update({e:2 for e in ("wav","flac","mp3","ogg")})
        if i.ext in VIDEO:out.update({"mp4":3,"webm":3})
        if self.build_ext:out.update({self.build_ext:5})
        if (self.build_ext=="nub" or i.ext=="nub") and (BASE/"tools/apphost.py").is_file():
            if sys.platform=="win32" and (BASE/"tools/app/base-x64.exe").is_file():out["exe"]=5
            out["apk"]=5
        out.pop(i.ext,None)
        return out
    def export(self,ext,destination,progress=None,*,confirm=False):
        i=self.info
        destination=Path(destination)
        if codec.extension(destination.name)!=ext:raise ValueError("Choose a ."+ext+" destination.")
        if os.path.lexists(destination):raise ValueError("Choose a new name. The existing file is unchanged.")
        if ext==i.suffix:
            if self.encoded:raise ValueError("Already encoded.")
            with self.source.open("rb") as src,codec.output_file(destination) as out:
                info=codec.encode(src,out,i.original,i.size,progress=progress)
                if info.sha256!=i.sha256:raise ValueError("The source changed.")
            return info
        op=0 if ext==i.ext else self.targets().get(ext,-1)
        rule=codec.decision(i.kind,op,True,op>=0)
        if rule not in (1,2,3) or rule==3 and not confirm:raise ValueError("This export needs confirmation.")
        with tempfile.TemporaryDirectory(dir=self.base) as tmp:
            out=Path(tmp)/("converted."+ext)
            if op==0:
                out=self.source
            elif op==1:
                image=picture(self.source,i.ext,preview=False).image
                if ext in ("jpg","bmp") and image.hasAlphaChannel():
                    matte=QImage(image.size(),QImage.Format.Format_RGB32);matte.fill(QColor("white"))
                    painter=QPainter(matte);painter.drawImage(0,0,image);painter.end();image=matte
                if not image.save(str(out),ext,94 if ext in ("jpg","webp") else -1):
                    raise ValueError("This picture format is unavailable.")
            elif op in (2,3):media_convert(self.source,out,ext,progress)
            elif op==5:
                if ext in ("exe","apk"):
                    import apphost
                    if i.size>apphost.nu.LIMIT:raise ValueError("Use source or bytecode up to 1 MiB.")
                    # Copy only the verified payload. Never execute the input, or
                    # treat its name or contents as a command or path.
                    sample=Path(tmp)/("program."+i.ext)
                    with self.source.open("rb") as f:raw=f.read(i.size+1)
                    if len(raw)!=i.size or hashlib.sha256(raw).hexdigest()!=i.sha256:
                        raise ValueError("The program changed. Reopen the file.")
                    sample.write_bytes(raw)
                    title="".join(c if c.isalnum() or c in " ._-+" else "_" for c in i.title[:52])
                    if not any(c.isalnum() for c in title):title="nu_ app"
                    options={}
                    if ext=="apk":
                        if not ((os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT")) and os.getenv("JAVA_HOME")):
                            raise ValueError("APK export needs Android SDK 35, Build Tools 35.0.1 and JDK 17. Set ANDROID_HOME and JAVA_HOME and reopen Files.")
                        options=dict(test=True,android_sdk=os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT"),
                            jdk=os.getenv("JAVA_HOME"),version=1,identifier="local.nuapp.demo"+i.sha256[:16])
                    apphost.build(sample,out,title=title,**options)
                elif ext=="nub":
                    import nu_language as nu
                    if i.size>2*nu.LIMIT:raise ValueError("Program exceeds the nu_ VM input limit")
                    out.write_bytes(nu.optimized(nu.compile_text(self.source.read_text("utf-8-sig"))))
                else:
                    import nu_project
                    nu_project.one(self.source,out)
            else:raise ValueError("Unsupported export")
            with out.open("rb") as src,codec.output_file(destination) as dst:
                size=out.stat().st_size;done=0;h=hashlib.sha256()
                while data:=src.read(262144):
                    done+=len(data);h.update(data);dst.write(data)
                    codec._progress(progress,done,size)
                if done!=size or op==0 and h.hexdigest()!=i.sha256:raise ValueError("The source changed.")
        return destination
