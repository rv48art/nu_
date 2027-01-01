#!/usr/bin/env python3
"""Check or recreate the 64-bit nu_ OS RC4 card image from the RC3 r2 archive.

With no arguments this checks the reconstructed bytes and writes nothing.
Use a normal account and --output-folder with a scratch folder outside the
release. This tool never opens a physical disk, mounts an image or uses a
network service. It does not update an installed system in place.
"""
import argparse
from contextlib import contextmanager
import hashlib
import lzma
import os
from pathlib import Path
import shutil
import stat
import struct
import sys

M = 1024**2
PAGE = 4096
GROUP = 256
STEP = PAGE * GROUP
BITMAP = GROUP // 8
ORIGINAL = 'nu_OS-2.1-RC3-Raspberry-Pi-4-5-arm64-r2.img.xz'
FILE = 'nu_OS-2.1-RC4-Raspberry-Pi-4-5-arm64.img.xz'
BLOCKS = 'Changed blocks.xz'
SOURCE = 'bd286e9fd9cd0b3291fda8e616c3c69fa9fee4cca90a0b614ed77416acee986c'
BEFORE = '56bce050e3b3fc906cb1a4ed54d60a6cbcbd548f90703cc4fdae6763eba9c0f8'
RAW = 'a4cb4cc6b904ff2fa76a25008fc330017511f5d1233ab65e4ca45439c9f7ea9d'
FIRMWARE = '7a5392d5c1a147baa9a1aca7fa3b2e23069d719ca382401393cd5948dcb3271d'
FIRM_START = 16384*512
ROOT = 1064960*512
LENGTH = 10116661248
DELTA = '@CHANGE_DIGEST@'
SIZE = int('0')  # exact reviewed delta size
STAMP = b'NU OS RC4 PI 4-5 ARM64\n'


def need(value, message):
    if not value:
        raise ValueError(message)


def regular(file):
    need(file.resolve(strict=True)==file and not file.is_symlink(),'Unexpected link '+file.name)
    s=file.stat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and
         not getattr(s,'st_file_attributes',0)&0x400,'Regular file required '+file.name)
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns


def hashfile(path):
    stamp=regular(path)
    with path.open('rb') as f:
        h=hashlib.file_digest(f,'sha256').hexdigest()
    need(regular(path)==stamp,'Input changed '+path.name)
    return h


@contextmanager
def archive(path, size, wanted):
    stamp=regular(path)
    need(stamp[2]==size and hashfile(path)==wanted,'Input digest '+path.name)
    with path.open('rb') as source, lzma.open(source,'rb',format=lzma.FORMAT_XZ) as stream:
        yield stream
        need(not stream.read(1),'Extra expanded bytes '+path.name)
    need(stamp==regular(path),'Input changed '+path.name)


def exact(src,n):
    b=src.read(n)
    need(len(b)==n,'Truncated input')
    return b


def differences(before,after):
    need(len(before)==len(after)==STEP,'Equal full groups required')
    if before==after:
        return bytes(BITMAP)
    bits=0
    pages=[]
    for i in range(GROUP):
        a=i*PAGE
        b=a+PAGE
        if before[a:b]!=after[a:b]:
            bits|=1<<i
            pages.append(after[a:b])
    return bits.to_bytes(BITMAP,'little')+b''.join(pages)


def apply(before,patch):
    need(len(before)==STEP,'One full group required')
    bits=int.from_bytes(exact(patch,BITMAP),'little')
    if not bits:
        return before
    replacement=exact(patch,bits.bit_count()*PAGE)
    new=bytearray(before)
    count=0
    while bits:
        low=bits & -bits
        offset=(low.bit_length()-1)*PAGE
        chunk=replacement[count:count+PAGE]
        need(before[offset:offset+PAGE]!=chunk,'Unexpected duplicate page')
        new[offset:offset+PAGE]=chunk
        count+=PAGE
        bits-=low
    return bytes(new)


def check_table(b):
    need(len(b)>=512 and b[510:512]==b'\x55\xaa' and b[440:444]==bytes.fromhex('bf305d8c'),'Boot record')
    table=[struct.unpack_from('<B3xII',b,450+16*k) for k in range(4)]
    need(table==[(12,16384,1048576),(131,1064960,18694144),(0,0,0),(0,0,0)],'Partition table')


class Disk:
    def __init__(self):
        self.offset=0
        self.firmware=hashlib.sha256()
        self.raw=hashlib.sha256()

    def update(self,block):
        pos=self.offset
        need(len(block)==STEP and pos+STEP<=LENGTH,'Raw size')
        if pos==0:
            check_table(block)
        if pos==ROOT:
            need(block[1080:1082]==b'\x53\xef' and
                 block[1128:1144]==bytes.fromhex('0c21954b9817454cb6b7bf132b445f21'),'Root identity')
        if pos<ROOT and pos+STEP>FIRM_START:
            self.firmware.update(block[max(0,FIRM_START-pos):ROOT-pos])
        self.raw.update(block)
        self.offset+=len(block)

    def verify(self):
        need(self.offset==LENGTH and self.firmware.hexdigest()==FIRMWARE,'Firmware partition and card length')
        need(self.raw.hexdigest()==RAW,'Reconstructed image digest')


def groups(base,delta):
    need(exact(delta,len(STAMP))==STAMP,'Expected the RC4 update')
    raw=hashlib.sha256()
    card=Disk()
    for pos in range(0,LENGTH,STEP):
        old=exact(base,STEP)
        raw.update(old)
        new=apply(old,delta)
        card.update(new)
        if pos%(1024*M)==0:
            print('Checked MiB',pos//M,flush=True)
        yield new
    need(not base.read(1) and not delta.read(1),'Extra data')
    need(raw.hexdigest()==BEFORE,'Earlier image mismatch')
    card.verify()


def expanded(path,size,digest):
    card=Disk()
    with archive(path,size,digest) as src:
        for i in range(LENGTH//STEP):
            card.update(exact(src,STEP))
    card.verify()


def area(folder,release):
    loc=folder.absolute()
    need(loc.is_dir() and loc.resolve(strict=True)==loc and not loc.is_relative_to(release)
         and all(p.resolve()==p and not p.is_symlink() for p in (loc,*loc.parents)),
         'Use an existing local output folder outside the release')
    need(not str(loc).startswith(('\\\\','//')),'Use local storage')
    final=loc/FILE
    part=loc/(FILE+'.partial')
    for p in (final,part):
        need(not os.path.lexists(p) and p.resolve()==p,'Choose another folder. A file already exists.')
    need(shutil.disk_usage(loc).free>=4300*M,'Choose a drive with at least 4300 MiB free')
    return part,final


def output(groups_iter,folder,release):
    part,final=area(folder,release)
    with part.open('xb') as f:
        original=regular(part)[:2]
        with lzma.LZMAFile(f,'wb',format=lzma.FORMAT_XZ,check=lzma.CHECK_CRC64,preset=3) as compressed:
            for i,data in enumerate(groups_iter):
                if i%128==0:
                    need(shutil.disk_usage(part.parent).free>=1050*M,'Keep free disk space for the system')
                need(compressed.write(data)==len(data),'Write archive')
        f.flush()
        os.fsync(f.fileno())
    stamp=regular(part)
    need(original==stamp[:2],'New file changed')
    sha=hashfile(part)
    print('Verifying the compressed output and expanded image',flush=True)
    expanded(part,stamp[2],sha)
    need(regular(part)==stamp and not os.path.lexists(final),'Output changed during verification')
    if os.name=='nt':
        part.rename(final)  # Windows refuses to replace an existing file.
    else:
        os.link(part,final,follow_symlinks=False)
        need(os.path.samefile(part,final) and part.parent==folder.absolute() and
             part.name==FILE+'.partial' and part.resolve()==part,'Unexpected output')
        part.unlink()
    need(regular(final)==stamp and hashfile(final)==sha,'Archive readback')
    print('Created',final)
    print('Archive SHA-256',sha)


def run(args):
    folder=Path(__file__).absolute().parent
    need(folder.resolve()==folder and folder.name=='Raspberry Pi' and
         folder.parent.name=='2.1-rc4','Run the release copy')
    need(sys.version_info>=(3,11) and len(DELTA)==64 and 0<SIZE<850*M,'Use Python 3.11+ and the verified release copy')
    home=folder.parent.parent
    base=home/'pi-64-rc3-r2'/ORIGINAL
    with archive(base,2648379752,SOURCE) as old, archive(folder/BLOCKS,SIZE,DELTA) as changes:
        stream=groups(old,changes)
        if args.output_folder is not None:
            output(stream,args.output_folder,home)
        else:
            for _ in stream:
                pass
            print('Checked the update without creating an image.')
    print('Expanded SHA-256',RAW)
    print('Verified both inputs, the boot record, firmware and expanded RC4 image.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-folder',type=Path,help='Create and verify an .img.xz in this existing local folder')
    try:
        run(parser.parse_args())
    except (ValueError,OSError,lzma.LZMAError,EOFError) as e:
        print('Stopped.',e,'Do not use a partial file.',file=sys.stderr)
        sys.exit(1)
