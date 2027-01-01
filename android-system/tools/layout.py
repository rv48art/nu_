"""Assemble the Goldfish GPT and Android logical partition metadata for our own product.
Other filesystems remain byte-identical to the pinned AOSP emulator reference.
No access to physical disks. Input and output use ordinary files only.
"""
from pathlib import Path
import zlib,struct,hashlib,os,uuid
MiB=1048576
def check(ok,reason):
    if not ok: raise ValueError(reason)
def sha(b):return hashlib.sha256(b).digest()
def crc(b):return zlib.crc32(b)&0xffffffff
def align(n,a=MiB):return (n+a-1)//a*a
def readat(f,pos,size):
    f.seek(pos)
    b=f.read(size)
    check(len(b)==size,'Unexpected end of image')
    return b
def copyregion(dst,pos,src,start,size):
    src.seek(start)
    dst.seek(pos)
    h=hashlib.sha256()
    while size>0:
        b=src.read(min(4*MiB,size))
        check(b,'Short partition')
        dst.write(b);h.update(b);size-=len(b)
    return h.hexdigest()
def hashregion(f,start,size):
    f.seek(start)
    h=hashlib.sha256()
    while size>0:
        v=f.read(min(4*MiB,size))
        check(v,'Truncated region')
        h.update(v);size-=len(v)
    return h.hexdigest()
def lp(raw):
    magic,maj,minor,z=struct.unpack_from('<IHHI',raw)
    check((magic,maj,minor,z)==(0x414c5030,10,0,128),'LP format')
    size=struct.unpack_from('<I',raw,44)[0]
    check(0<size<=len(raw)-z and sha(raw[:12]+bytes(32)+raw[44:z])==raw[12:44] and sha(raw[z:z+size])==raw[48:80],'LP metadata checksum')
    headers=[struct.unpack_from('<III',raw,80+12*i) for i in range(4)]
    check(headers==[(0,5,52),(260,5,24),(380,2,48),(476,1,64)],'Unexpected emulator LP layout')
    names=[];parts={}
    for i in range(5):
        name,a,index,count,group=struct.unpack_from('<36sIIII',raw,z+i*52)
        name=name.rstrip(b'\0').decode('ascii')
        check((a,index,count,group)==(1,i,1,1),'Partition attributes')
        sectors,kind,offset,disk=struct.unpack_from('<QIQI',raw,z+260+24*i)
        check(kind==0 and disk==0 and sectors%8==0 and offset%2048==0,'Unsupported extent')
        parts[name]=(offset*512,sectors*512)
        names.append(name)
    check(names==['system','system_dlkm','system_ext','product','vendor'],'Slot inventory')
    group_limit=struct.unpack_from('<Q',raw,z+380+48+40)[0]
    device_size=struct.unpack_from('<Q',raw,z+476+16)[0]
    first=MiB
    for start,length in sorted(parts.values()):
        check(start>=first and length>0 and start+length<=device_size,'Invalid or overlapping logical partition')
        first=start+length
    check(sum(n for o,n in parts.values())<=group_limit<=device_size,'LP group size')
    return parts,device_size
def gpt(f,offset,length):
    data=bytearray(readat(f,offset,512))
    head=struct.unpack_from('<8s4I4Q16sQIII',data)
    sig,ver,n,c,res,here,other,first,last,diskguid,loc,count,stride,checksum=head
    check((sig,ver,n,res,here,count,stride)==(b'EFI PART',65536,92,0,offset//512,128,128),'Emulator GPT layout')
    check((other*512==length-512 if here==1 else other==1) and first==34 and last==(length//512)-34,'GPT boundaries')
    check(crc(data[:16]+bytes(4)+data[20:n])==c,'GPT header CRC')
    table=bytearray(readat(f,loc*512,16384))
    check(crc(table)==checksum and not any(table[256:]),'GPT table CRC or extra partitions')
    check(data[92:]==bytes(420) and struct.unpack_from('<QQ',table,32)==(2048,4095),'Unexpected VBMeta placement')
    check(struct.unpack_from('<QQ',table,160)==(4096,length//512-2049),'Unexpected super partition placement')
    return data,table
def read_layout(f):
    n=os.fstat(f.fileno()).st_size
    check(n%MiB==0 and n>100*MiB,'Goldfish image bounds')
    a,table=gpt(f,512,n)
    b,copy=gpt(f,n-512,n)
    check(table==copy and a[56:72]==b[56:72],'Inconsistent GPT copies')
    prefix=readat(f,0,MiB)
    check(prefix[510:512]==b'\x55\xaa' and prefix[450]==238,'Protective MBR')
    start=2*MiB
    block=readat(f,start,MiB)
    geo=block[4096:8192]
    check(geo==block[8192:12288] and geo[:4]==b'gDla' and sha(geo[:8]+bytes(32)+geo[40:52])==geo[8:40],'Super metadata geometry')
    check(struct.unpack_from('<III',geo,40)==(65536,2,4096),'Super metadata slots')
    sheet=block[12288:12288+65536]
    check(sheet*4==block[12288:12288+4*65536],'LP slots differ')
    p,d=lp(sheet)
    check(d==n-3*MiB,'LP and GPT size mismatch')
    return p,d
def build(source,product,vbmeta,output):
    output=Path(output)
    check(not os.path.lexists(output) and output.suffix=='.img','Use a fresh image path')
    with Path(source).open('rb') as src,Path(product).open('rb') as pro,output.open('xb') as f:
        p,size=read_layout(src)
        old=size+3*MiB
        old_start=2*MiB
        n=os.fstat(pro.fileno()).st_size
        check(n%4096==0 and 370*MiB<n<48*1024*MiB,'Unexpected product size')
        check(readat(pro,n-64,4)==b'AVBf' and vbmeta[:4]==b'AVB0' and 256<len(vbmeta)<=65536,'Missing AVB metadata')
        target=p.copy()
        o=p['product'][0]
        target['product']=(o,n)
        target['vendor']=(align(o+n),p['vendor'][1])
        new_size=align(sum(target['vendor']))+16*MiB
        total=new_size+3*MiB
        print('Android GPT',total,'product',n,flush=True)
        a,table=gpt(src,512,old)
        b,_=gpt(src,old-512,old)
        struct.pack_into('<Q',table,168,4096+new_size//512-1)
        last=total//512-1
        for backup,block in [(False,a),(True,b)]:
            struct.pack_into('<QQ',block,24,last if backup else 1,1 if backup else last)
            struct.pack_into('<Q',block,48,last-33)
            struct.pack_into('<Q',block,72,last-32 if backup else 2)
            struct.pack_into('<I',block,88,crc(table))
            struct.pack_into('<I',block,16,0)
            struct.pack_into('<I',block,16,crc(block[:92]))
        mbr=bytearray(readat(src,0,512))
        struct.pack_into('<I',mbr,458,min(last,0xffffffff))
        f.write(mbr);f.write(a);f.write(table)
        f.seek(MiB);f.write(vbmeta)
        meta=bytearray(readat(src,old_start,MiB))
        sheet=meta[12288:12288+65536]
        for j,(key,(start,count)) in enumerate(target.items()):
            struct.pack_into('<QIQI',sheet,128+260+24*j,count//512,0,start//512,0)
        struct.pack_into('<Q',sheet,128+380+48+40,new_size-8*MiB)
        struct.pack_into('<Q',sheet,128+476+16,new_size)
        z=struct.unpack_from('<I',sheet,44)[0]
        sheet[48:80]=sha(sheet[128:128+z]);sheet[12:44]=bytes(32);sheet[12:44]=sha(sheet[:128])
        check(lp(sheet)==(target,new_size),'Invalid output LP')
        meta[12288:12288+65536*4]=sheet*4
        f.seek(old_start);f.write(meta)
        hashes={}
        for key,(start,count) in target.items():
            hashes[key]=copyregion(f,old_start+start,pro if key=='product' else src,0 if key=='product' else old_start+p[key][0],count)
            print('partition',key,count,hashes[key][:12],flush=True)
        f.seek(total-33*512);f.write(table);f.write(b)
        f.flush();os.fsync(f.fileno())
    with output.open('rb') as f:
        check(read_layout(f)==(target,new_size),'Verify final layout')
        check(readat(f,MiB,len(vbmeta))==vbmeta,'Metadata readback')
        for key,(start,count) in target.items():
            check(hashregion(f,2*MiB+start,count)==hashes[key],'Partition readback failed '+key)
    return {'size':total,'sha256_partitions':hashes,'layout':target}
