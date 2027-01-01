"""Inspect or regenerate a Cuttlefish ARM64 virtual phone super partition.
Inputs are ordinary files only. The official virtual device uses three copies of
the logical partition table plus three backups and a read-only EROFS product.
"""
from pathlib import Path
import os,sys,struct,hashlib,zipfile,io,json,shutil
import verify
root=Path(os.environ['NU_ROOT'])
w=Path(os.environ['NU_WORK']);d=w/'arm-phone'
stock=d/'stock'
sys.path.insert(0,str(root/'tools'))
import boot
from layout import MiB,align,readat,check,sha,hashregion
os.environ['PATH']=str(w/'linux-tools/bin')+';'+os.environ['PATH']
bs=4096
total=8192*MiB
expected={'system_a','product_a','system_ext_a','system_b','vendor_a','vendor_dlkm_a','system_dlkm_a','odm_a','odm_dlkm_a'}
def parsed(block):
    geo=block[4096:8192]
    check(geo==block[8192:12288] and geo[:4]==b'gDla' and sha(geo[:8]+bytes(32)+geo[40:52])==geo[8:40],'Geometry checksum')
    check(struct.unpack_from('<III',geo,40)==(65536,3,4096),'Geometry')
    table=block[12288:12288+65536]
    check(len(table)==65536 and all(table==block[12288+i*65536:12288+(i+1)*65536] for i in range(6)),'Slot metadata mismatch')
    magic,maj,minor,z=struct.unpack_from('<IHHI',table)
    check((magic,maj,minor,z)==(0x414c5030,10,2,256),'Cuttlefish format')
    size=struct.unpack_from('<I',table,44)[0]
    check(size==1352 and sha(table[:12]+bytes(32)+table[44:z])==table[12:44] and sha(table[z:z+size])==table[48:80],'LP metadata checksum')
    headers=[struct.unpack_from('<III',table,80+12*i) for i in range(4)]
    check(headers==[(0,16,52),(832,9,24),(1048,5,48),(1288,1,64)],'Unexpected device profile')
    check(struct.unpack_from('<QIIQ36sI',table,z+1288)==(2048,MiB,0,total,b'super'+bytes(31),0),'Super block device')
    sizes={};maxima={}
    for i in range(5):
        _,flags,maximum=struct.unpack_from('<36sIQ',table,z+1048+48*i)
        check(flags==0,'Group flags')
        sizes[i]=0;maxima[i]=maximum
    parts={}
    first=MiB
    for i in range(16):
        name,attr,index,count,group=struct.unpack_from('<36sIIII',table,z+i*52)
        name=name.rstrip(b'\0').decode('ascii')
        check(count in (0,1) and attr==1 and index==len(parts) and group in (1,2,3,4),'Partition attributes')
        check((not count)==(name not in expected),'Slot inventory')
        if not count:continue
        n,t,sec,disk=struct.unpack_from('<QIQI',table,z+832+index*24)
        check(t==0 and sec%2048==0 and disk==0 and n%8==0 and n>0 and sec*512>=first,'Logical extent')
        first=(sec+n)*512;check(first<=total,'Device size')
        parts[name]=(sec*512,n*512)
        sizes[group]+=n*512
    check(set(parts)==expected and all(sizes[i]<=maxima[i] for i in sizes),'Logical groups')
    return parts
def rewritten(block,length):
    old=parsed(block)
    check(length%bs==0 and MiB<length<5400*MiB,'Product size')
    patched=bytearray(block)
    t=bytearray(block[12288:12288+65536])
    pos=MiB
    for index,name in enumerate(old):
        n=length if name=='product_a' else old[name][1]
        struct.pack_into('<QIQI',t,256+832+index*24,n//512,0,pos//512,0)
        pos+=align(n)
    t[48:80]=sha(t[256:256+1352]);t[12:44]=sha(t[:12]+bytes(32)+t[44:256])
    patched[12288:12288+6*65536]=t*6
    new=parsed(patched)
    check(all(old[name][1]==new[name][1] for name in old if name!='product_a'),'Other extents')
    return bytes(patched),new
def chunks(r):
    header=struct.unpack('<I4H4I',r.read(28))
    check(header[:7]==(0xed26ff3a,1,0,28,12,4096,total//4096) and 1<=header[7]<65536 and header[8]==0,'Sparse header')
    here=0
    for i in range(header[7]):
        kind,pad,n,sz=struct.unpack('<HHII',r.read(12))
        check(n>0 and here+n*bs<=total and pad==0 and kind in (0xcac1,0xcac2,0xcac3),'Sparse bounds')
        length=n*bs
        check(sz==12+{0xcac1:length,0xcac2:4,0xcac3:0}[kind],'Sparse chunk size')
        if kind==0xcac3:
            yield here,length,None
            here+=length;continue
        fill=r.read(4) if kind==0xcac2 else None
        while length:
            count=min(4*MiB,length)
            buf=fill*(count//4) if fill else r.read(count)
            check(len(buf)==count,'Truncated extent')
            yield here,count,buf
            length-=count;here+=count
    check(here==total and not r.read(1),'Trailing data')
def write(file,data):
    if not file.exists():
        with file.open('xb') as f:f.write(data)
    check(file.resolve()==file and file.read_bytes()==data,'Changed '+file.name)
def extract():
    from asset_paths import arm
    archive=arm(d/'inputs')
    check(archive.is_file() and archive.resolve()==archive and d.resolve()==d and stock.resolve()==stock and d.drive=='D:','Reference paths')
    check(boot.sha(archive)=='2e28335423abb020bba47a8c2f3836e59151e7dd0e56a727b58c4680f0e1c538','Unexpected reference')
    stock.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for i in z.infolist():
            if i.filename=='super.img':continue
            check('/' not in i.filename and '\\' not in i.filename and '..' not in i.filename and ':' not in i.filename and i.file_size<=64*MiB,'Archive name')
            write(stock/i.filename,z.read(i))
        block=bytearray(MiB)
        hashes={};files={};counts={}
        with z.open('super.img') as r:
            try:
                for pos,n,b in chunks(r):
                    if pos<MiB:
                        if b is not None:block[pos:min(MiB,pos+n)]=b[:MiB-pos]
                        if pos+n<=MiB:continue
                    if not hashes:
                        parts=parsed(block);write(stock/'lp.bin',block)
                        for name,(offset,length) in parts.items():
                            out=stock/(name+'.img')
                            files[name]=None if out.exists() else out.open('xb')
                            hashes[name]=hashlib.sha256();counts[name]=0
                    for name,(where,amount) in parts.items():
                        start=max(where,pos);end=min(pos+n,where+amount)
                        while start<end:
                            stop=min(start+4*MiB,end)
                            data=bytes(stop-start) if b is None else b[start-pos:stop-pos]
                            if files[name]:files[name].write(data)
                            hashes[name].update(data)
                            counts[name]+=len(data);start=stop
            finally:
                for f in files.values():
                    if f:f.close()
    report={}
    for name,(pos,n) in parts.items():
        p=stock/(name+'.img')
        check(p.resolve()==p and n==counts[name]==p.stat().st_size and hashes[name].hexdigest()==boot.sha(p),'Partition '+name)
        with p.open('rb') as r:header=readat(r,1024,4).hex()
        print(name,pos,n,header,hashes[name].hexdigest()[:16],flush=True)
        report[name]=dict(offset=pos,size=n,header=header,sha256=hashes[name].hexdigest())
    write(stock/'partitions.json',(json.dumps(report,indent=2)+'\n').encode())
    reference=parsed(block)
    _,unchanged=rewritten(block,reference['product_a'][1])
    check(reference==unchanged,'LP round trip')
    a=boot.load(w/'avbtool.py')
    parent,children=boot.parse(a,stock/'vbmeta.img')
    boot.signature(a,parent)
    for desc in children:
        if not isinstance(desc,a.AvbChainPartitionDescriptor):continue
        name=desc.partition_name
        blob,_=boot.parse(a,stock/(name+'.img'))
        hdr=a.AvbVBMetaHeader(blob[:256])
        check(hdr.flags==0 and hdr.algorithm_type!=0 and a.verify_vbmeta_signature(hdr,blob),'Original '+name)
        off=hdr.SIZE+hdr.authentication_data_block_size+hdr.public_key_offset
        check(desc.public_key==blob[off:off+hdr.public_key_size],'Original child signer '+name)
        print('AVB child signature and pinned public key',name,desc.rollback_index_location,flush=True)
    _,child=boot.parse(a,stock/'vbmeta_system.img')
    prod,=[i for i in child if getattr(i,'partition_name','')=='product']
    check(prod.image_size==221851648,'Product bytes')
    f=stock/'product.ero.img'
    if not f.exists():
        with (stock/'product_a.img').open('rb') as old,f.open('xb') as out:
            for i in range(prod.image_size//4096):out.write(old.read(4096))
    with (stock/'product_a.img').open('rb') as old:check(hashregion(old,0,prod.image_size)==boot.sha(f),'EROFS readback')
    print('EROFS',prod.image_size,boot.sha(f))
if __name__=='__main__':extract()
