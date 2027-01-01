"""Virtual block map for read-only partitions of the private ARM64 phone.

No physical disks, mounts, network servers or user files. The drive handed to
QEMU is a fresh qcow2 overlay. All backing extents are ordinary build files.
"""
from pathlib import Path
import os,sys,hashlib,struct,uuid,json,binascii,subprocess as sp,re
from partitions import check,boot,parsed,total,MiB,stock,d,w,expected
from sign import pubkey
from kernel_inputs import pinned
work=Path(os.environ['NU_PWORK'])
bin=work/'tools/qemu'
pool=Path(os.environ['NU_DISK'])
release=Path(os.environ['NU_OUTPUT'])/'ARM64 Phone'
version='NU17P01'
job=d/version
product=pool/'test/arm-phone'/version/'product.img'
pin='0bdd857f114e05bc339899612437c686bf62d239ce315057a9c047e5d81269f2'
rootkey='ec530c654baa0214e4efff74bdbcb970f195f667fd418065e4478ccbe923cb91'
def verify_inputs(full=True):
    rec=json.loads((job/'sealed.json').read_bytes())
    check(job.resolve()==job and job.drive=='D:' and stock.resolve()==stock and product.resolve()==product and
          pool.resolve()==pool and product.drive=='E:','Local image set')
    check(rec['verification_flags']==0 and rec['verified_metadata_digest']==pin and rec['developer_root']==rootkey,'Reference development build')
    check(rec['product_sha256']=='bcb450dd451f7546593a1f387c20d7834bea827e2ea000df28448cb56d15fde4','Pinned product')
    a=boot.load(w/'avbtool.py')
    top,entries=boot.parse(a,job/'vbmeta.img')
    root=boot.signature(a,top)
    check(hashlib.sha256(pubkey(root,top)).hexdigest()==rootkey,'Pinned developer public key')
    h=hashlib.sha256(top);length=len(top)
    collected=set()
    for entry in entries:
        if not isinstance(entry,a.AvbChainPartitionDescriptor):continue
        name=entry.partition_name
        check(name in ('vbmeta_system','vbmeta_system_dlkm','vbmeta_vendor_dlkm','boot','init_boot'),'Known chain')
        f=(job if name=='vbmeta_system' else stock)/(name+'.img')
        blob,des=boot.parse(a,f)
        header=a.AvbVBMetaHeader(blob[:256])
        check(header.flags==0 and header.algorithm_type!=0 and a.verify_vbmeta_signature(header,blob)
              and pubkey(header,blob)==entry.public_key,'Selected AVB child '+name)
        check(name not in collected and header.rollback_index_location in (0,entry.rollback_index_location),'AVB child location')
        if name=='vbmeta_system':
            tree,=[e for e in des if getattr(e,'partition_name','')=='product']
            check(tree.root_digest.hex()==rec['verity_root'],'Product descriptor')
        h.update(blob);length+=len(blob);collected.add(name)
    check(h.hexdigest()==pin and len(collected)==5,'Combined vbmeta')
    stockmap=json.loads((stock/'partitions.json').read_bytes())
    parts=parsed((job/'lp.bin').read_bytes())
    logical={}
    for name,(offset,n) in parts.items():
        path=product if name=='product_a' else stock/(name+'.img')
        expected_digest=rec['product_sha256'] if name=='product_a' else stockmap[name]['sha256']
        check(rec['logical_parts'][name]==[offset,n] and path.resolve()==path and path.stat().st_size==n,'Partition record')
        logical[name]=(offset,n,path,expected_digest)
        if full:
            print('Reading',name,n,flush=True)
            check(boot.sha(path)==expected_digest,'Input hash '+name)
    check(set(logical)==expected and len(logical)==9,'All logical partitions')
    print('AVB child signatures, digest and logical placement verified',length,flush=True)
    return logical,length
def regular(p):
    check(p.resolve()==p and p.is_absolute() and p.drive in ('D:','E:') and p.is_file()
          and p.stat().st_nlink==1 and p.stat().st_size>0 and
          not any(c in str(p) for c in ('\x00','"',',','\n','\r')),'Normal image file '+p.name)
    return p
def tool(folder,*args,limit=120):
    result=sp.run([bin/'qemu-img.exe',*args],cwd=folder,stdin=sp.DEVNULL,stderr=sp.PIPE,
              stdout=sp.PIPE,timeout=limit,creationflags=sp.CREATE_NO_WINDOW)
    if result.returncode:raise ValueError('qemu-img '+str(args[0])+': '+result.stderr.decode('utf8','replace')[-550:])
    return result.stdout
def pad(n,base=MiB):return (n+base-1)//base*base
def uid(s):return uuid.uuid5(uuid.NAMESPACE_URL,'https://nu.invalid/lab/'+version+'/'+s)
def tables(layout,end,identity='virtual-disk'):
    check(identity in ('virtual-disk','cf-companion'),'Known VM disk')
    sector=512;count=128;entry=128
    g=bytearray(count*entry)
    previous=34
    for i,(name,start,size) in enumerate(layout):
        check(re.fullmatch('[a-z0-9_]{2,36}',name) and start%MiB==0 and size%sector==0 and
              start//sector>=previous and size,'Partition bounds '+name)
        first=start//sector
        previous=first+size//sector
        typ=uuid.UUID('0fc63daf-8483-4772-8e79-3d69d8477de4')
        struct.pack_into('<16s16sQQQ72s',g,i*entry,typ.bytes_le,uid(name if identity=='virtual-disk' else 'host-'+name).bytes_le,first,previous-1,0,name.encode('utf-16le'))
    last=end//sector-1
    check(last-33>=previous,'Backup map')
    def crc(data):return binascii.crc32(data)&0xffffffff
    def make(here,other,pos):
        b=bytearray(512)
        struct.pack_into('<8s4I4Q16sQIII',b,0,b'EFI PART',65536,92,0,0,here,other,34,last-33,
                         uid(identity).bytes_le,pos,count,entry,crc(g))
        struct.pack_into('<I',b,16,crc(b[:92]))
        return b
    mbr=bytearray(512)
    struct.pack_into('<8BII',mbr,446,0,0,2,0,238,255,255,255,1,min(last,0xffffffff))
    mbr[510:]=bytes.fromhex('55aa')
    return bytes(mbr+make(1,last,2)+g).ljust(MiB,b'\0'),bytes(g+make(last,1,last-32)).rjust(MiB,b'\0')
def assemble(folder,logical):
    check(folder.is_relative_to(work/'machines') and folder.resolve()==folder and folder.drive=='D:' and not folder.exists(),'New VM directory')
    folder.mkdir()
    extents=[];layout=[];offset=MiB
    def region(name,n,file=None):
        nonlocal offset
        start=pad(offset)
        layout.append((name,start,n))
        offset=start+n
        if file:extents.append((start,n,file))
        return start
    for name in ['boot','init_boot','vendor_boot','vbmeta','vbmeta_system','vbmeta_system_dlkm','vbmeta_vendor_dlkm']:
        f=regular((job if name in ('vbmeta','vbmeta_system') else stock)/(name+'.img'))
        n=f.stat().st_size
        r=region(name+'_a',pad(n))
        extents.append((r,n,f))
    for name,mb in [('misc',4),('frp',1),('metadata',64),('persist',16)]:
        region(name,mb*MiB)
    base=region('super',total)
    extents.append((base,MiB,regular(job/'lp.bin')))
    for name,(start,n,file,digest) in logical.items():extents.append((base+start,n,regular(file)))
    region('userdata',8*1024*MiB)
    length=pad(offset)+MiB
    first,last=tables(layout,length)
    head=folder/'first.gpt';tail=folder/'last.gpt'
    head.write_bytes(first);tail.write_bytes(last)
    extents=[(0,MiB,head)]+sorted(extents)+[(length-MiB,MiB,tail)]
    description=['# Disk DescriptorFile','version=1','CID=29818122','parentCID=ffffffff','createType="twoGbMaxExtentFlat"','','# Extent description']
    pos=0
    tests=[]
    for i,(start,n,file) in enumerate(extents):
        check(start>=pos and start%512==n%512==0 and n==file.stat().st_size,'Image range '+file.name)
        if start>pos:
            gap=start-pos
            if gap<=MiB:
                gapname='pad'+str(i)+'.bin'
                (folder/gapname).write_bytes(bytes(gap))
                description.append('RW %d FLAT "%s" 0'%(gap//512,gapname))
            else:
                gapname='gap'+str(i)+'.vmdk'
                tool(folder,'create','-q','-f','vmdk','-o','subformat=monolithicSparse',gapname,str(gap))
                description.append('RW %d SPARSE "%s"'%(gap//512,gapname))
        description.append('RW %d FLAT "%s" 0'%(n//512,file.as_posix()))
        tests.append((start,n,file))
        pos=start+n
    check(pos==length,'Virtual disk length')
    desc=folder/'android.vmdk'
    desc.write_text('\n'.join(description)+'\n','ascii',newline='\n')
    # The descriptor is generated here before being opened as immutable backing.
    check(desc.stat().st_size<16384,'Descriptor length')
    info=json.loads(tool(folder,'info','-f','vmdk','--output=json',desc.name))
    check(info['virtual-size']==length,'Parsed size')
    tool(folder,'create','-q','-f','qcow2','-F','vmdk','-b',desc.name,'guest.qcow2')
    for start,n,file in tests:
        count=min(n//512,8)
        out='at-'+str(start)+'.sample'
        sector=(start+n)//512-count if file==tail else start//512
        opts='driver=raw,offset='+str(sector*512)+',size='+str(count*512)+',file.driver=qcow2,file.file.driver=file,file.file.filename=guest.qcow2'
        tool(folder,'convert','--image-opts','-O','raw',opts,out)
        with file.open('rb') as f:
            if file==tail:f.seek(-count*512,2)
            check((folder/out).read_bytes()==f.read(count*512),'Readback at '+file.name)
    (folder/'layout.json').write_text(json.dumps(layout,indent=2)+'\n','ascii')
    print('Verified',len(tests),'mapped extents',length,'bytes in overlay',flush=True)
    return layout
if __name__=='__main__':
    check(len(sys.argv)==2 and re.fullmatch('armmap[0-9]+',sys.argv[1]),'Map test')
    assemble(work/'machines'/sys.argv[1],verify_inputs(False)[0])
