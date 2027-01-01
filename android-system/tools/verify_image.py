"""Read back a private Android Emulator build, including the AVB hash trees.

No device operations. Read each system image sector once using a read-only
Windows handle. Verify the signed manifests with Android's own avbtool.
"""
from pathlib import Path
import hashlib,sys,os,json,re,stat
import boot,layout,storage_audit
from layout import MiB,readat,check
w=Path(os.environ['NU_WORK'])
disk=Path(os.environ['NU_DISK'])
release=Path(os.environ['NU_OUTPUT'])
stock='9ff93858f8162f25ba9b087ccd867a9332763ae9c6ac189eebc0068eec76e759'
project='d582c0b41b53966483e8effbe069cb097ec1ec5c1dd8d1c82998b381d5539d67'
def digest(data):
    return hashlib.sha256(data).hexdigest()
def signed(a,blob):
    hdr=a.AvbVBMetaHeader(blob[:256])
    check(hdr.algorithm_type>0 and hdr.flags==0 and a.verify_vbmeta_signature(hdr,blob),'Signed AVB metadata')
    aux=hdr.SIZE+hdr.authentication_data_block_size
    begin=aux+hdr.descriptors_offset
    off=aux+hdr.public_key_offset
    return blob[off:off+hdr.public_key_size],a.parse_descriptors(blob[begin:begin+hdr.descriptors_size])
def metadata(a,image,record):
    with image.open('rb') as r:
        m,_=layout.read_layout(r)
        buf=readat(r,MiB,128*1024)
    head=a.AvbVBMetaHeader(buf[:256])
    blob=buf[:head.SIZE+head.authentication_data_block_size+head.auxiliary_data_block_size]
    key,root=signed(a,blob)
    chain,pub=boot.system_chain(a,image)
    signer,child=signed(a,chain)
    link,=[p for p in root if isinstance(p,a.AvbChainPartitionDescriptor)]
    check(link.partition_name=='system' and link.rollback_index_location==1 and pub==signer==link.public_key,'System chain')
    h=digest(blob+chain)
    if record:
        check(head.algorithm_type==2 and digest(key)==project==record['avb']['key'],'nu_ signing identity')
        check(h==record['avb']['digest'] and record['avb']['verified'] and h in record['boottext'],'AVB digest')
        check({k:list(pair) for k,pair in m.items()}==record['layout'],'Partition map')
    else:
        check(h=='8fb4071aafc5a55285e48da64a6a1a415259415673936b4e891aa51063693de2','Android reference metadata')
    entries=[p for p in root+child if isinstance(p,a.AvbHashtreeDescriptor)]
    trees={p.partition_name:p for p in entries}
    check(len(trees)==len(entries)==5 and trees.keys()==m.keys(),'Verity inventory')
    if record:check(trees['product'].root_digest.hex()==record['avb']['root'],'Project hash tree root')
    return m,trees,dict(sha256=h,rootKey=digest(key),systemKey=digest(pub),verifiedSignatures=2,flags=[0,0])
class CheckTree:
    """Compare every data block to the root and every stored tree byte.

    The descriptor selects SHA-1 or SHA-256 exactly as specified by Android.
    A level has 128 padded digest slots per 4096-byte block. Child levels are
    placed after their parents. This holds one partition's tree in RAM.
    """
    def __init__(self,t,n):
        check(t.dm_verity_version==1 and t.flags==0 and t.hash_algorithm in ('sha1','sha256') and
              t.data_block_size==t.hash_block_size==4096 and 4096<t.image_size==t.tree_offset and
              t.image_size%4096==t.tree_size%4096==0 and t.tree_offset+t.tree_size<=n,'Verity layout '+t.partition_name)
        self.t=t
        self.leaves=bytearray()
        self.stored=hashlib.sha256()
        self.base=hashlib.new(t.hash_algorithm,t.salt)
        self.pad=bytes(32-self.base.digest_size)
        self.length=0
        self.pos=0
    def level(self,buf,out):
        check(len(buf)%4096==0,'Aligned verity data')
        for i in range(0,len(buf),4096):
            state=self.base.copy()
            state.update(buf[i:i+4096])
            out.extend(state.digest())
            if self.pad:out.extend(self.pad)
    def feed(self,v):
        limit=self.t.tree_offset
        start=self.pos;end=start+len(v)
        if start<limit:self.level(v[:min(limit,end)-start],self.leaves)
        a=max(start,limit);b=min(end,limit+self.t.tree_size)
        if a<b:
            self.stored.update(v[a-start:b-start]);self.length+=b-a
        self.pos=end
    def finish(self):
        check(self.length==self.t.tree_size and len(self.leaves)==self.t.image_size//4096*32,'Verity coverage')
        levels=[]
        current=self.leaves
        while len(current)>32:
            current.extend(bytes(-len(current)%4096))
            levels.append(current)
            nxt=bytearray()
            self.level(memoryview(current),nxt)
            current=nxt
        check(current[:self.base.digest_size]==self.t.root_digest,'AVB data root mismatch '+self.t.partition_name)
        packed=hashlib.sha256()
        for data in reversed(levels):packed.update(data)
        check(sum(map(len,levels))==self.t.tree_size and packed.digest()==self.stored.digest(),
              'AVB stored tree mismatch '+self.t.partition_name)
        return dict(data=self.t.image_size,tree=self.t.tree_size,levels=len(levels),tree_sha256=packed.hexdigest(),
            algorithm=self.t.hash_algorithm,root=self.t.root_digest.hex(),blocks=self.t.image_size//4096)
def check_image(image,record=None,launcher=None):
    storage_audit.normal(image)
    state=image.stat();total=state.st_size
    check(total%MiB==0 and total<48*1024*MiB,'Image size')
    if record:
        check(total==record['size'],'Recorded image length')
        if launcher:check(launcher['imageSize']==total and record['avb']['digest']==launcher['digest'],'Launcher identity')
    os.environ['PATH']=str(w/'linux-tools/bin')+';'+os.environ['PATH']
    a=boot.load(w/'avbtool.py')
    m,trees,proof=metadata(a,image,record)
    print('AVB root and Android system signatures verified',proof['sha256'],flush=True)
    sections=[]
    pos=0
    for start,length,name in sorted((offset+2*MiB,n,k) for k,(offset,n) in m.items())+[(total,0,None)]:
        check(start>=pos and 0<=start<=total and start%4096==length%4096==0,'Partition bounds')
        if pos<start:sections.append((pos,start-pos,'Layout'))
        if length:sections.append((start,length,name))
        pos=start+length
    check(sum(n for _,n,_ in sections)==total and (not launcher or len(launcher['regions'])==len(sections)),'Full coverage')
    pos=0;idx=0;whole=hashlib.sha256();part=hashlib.sha256()
    verified={};regions=[];verifier=None;mark=0
    for block in storage_audit.direct(image):
        whole.update(block)
        remain=memoryview(block)
        while remain:
            start,n,k=sections[idx]
            if start==pos and k!='Layout':verifier=CheckTree(trees[k],n)
            take=min(len(remain),n+start-pos)
            check(take>0,'Sector offset')
            part.update(remain[:take])
            if verifier:verifier.feed(remain[:take])
            remain=remain[take:]
            pos+=take
            if pos==start+n:
                sha=part.hexdigest()
                row=dict(offset=start,length=n,digest=sha,critical=k=='Layout',name=k)
                if launcher:check(row==launcher['regions'][idx],'Launcher region '+str(idx))
                regions.append(row)
                if k!='Layout':
                    if record:check(record['sha256_partitions'][k]==sha,'Partition digest '+k)
                    verified[k]=verifier.finish();verifier=None
                    print('Verified',k,n,'bytes',verified[k]['blocks'],'verity blocks',flush=True)
                part=hashlib.sha256();idx+=1
        if pos-mark>=2048*MiB:print('Read',pos//MiB,'MiB',flush=True);mark=pos
    check(state.st_mtime_ns==image.stat().st_mtime_ns and image.stat().st_size==pos==total and idx==len(sections),'File changed')
    check(len(verified)==5 and list(verified).count('product')==1,'Incomplete tree checks')
    if record is None:check(whole.hexdigest()==stock,'Official reference hash')
    return dict(bytes=pos,sha256=whole.hexdigest(),sector_read=True,regions=regions,verification=proof,partitions=verified)
def save(file,record):
    check(file.resolve()==file and file.is_relative_to(w/'logs'),'Evidence path')
    b=(json.dumps(record,indent=2)+'\n').encode()
    if not file.exists():
        with file.open('xb') as f:f.write(b)
    check(file.read_bytes()==b,'Retained check is different')
def run(tag='reference',build=None):
    check(w.resolve()==w and w.drive=='D:' and os.name=='nt','Build workspace')
    if tag=='reference':
        folder=w/'reference/x86_64'
        from asset_paths import x86
        proof=check_image(x86(folder))
    else:
        check(tag in ('full2','full3','full4','nu3') and re.fullmatch('win[0-9]+',build or ''),'Edition')
        launch=json.loads((w/'launchers'/build/'SystemFiles.json').read_bytes())
        rec=json.loads((w/tag/'delivery.json').read_bytes())
        folder=disk/'test'/tag/'x86_64'
        if not folder.exists():folder=release/'system/x86_64'
        check(folder.drive=='E:' and folder.resolve()==folder and launch['build']==rec['version'],'Build location')
        check(launch['apps']==[p['id'] for p in rec['packages']],'Application catalogue')
        check(set(f.relative_to(folder).as_posix() for f in folder.rglob('*') if f.is_file())==
              {'system.img'}|{row['path'] for row in launch['files']},'All emulator files')
        for row in launch['files']:
            part=folder/row['path']
            check(part.resolve()==part and part.is_relative_to(folder),'System file path')
            storage_audit.verify(part,row['size'],row['digest'])
        proof=check_image(folder/'system.img',rec,launch)
        proof.update(build=rec['version'],files=len(launch['files'])+1,packages=len(launch['apps']))
    save(w/'logs'/('disk-audit-'+tag+'.json'),proof)
    print('PASS',tag,proof['bytes'],proof['sha256'],flush=True)
if __name__=='__main__':run(*sys.argv[1:])
