"""Sign the product's AVB metadata and the Android Virtual Device Trust Chain with
per-project developer keys. No device management or flashing commands."""
from partitions import *
from product import put
from layout import sha
import subprocess as sp,re
def pubkey(header,blob):
    off=header.SIZE+header.authentication_data_block_size+header.public_key_offset
    return blob[off:off+header.public_key_size]
def signer(a,original,descriptors,key,dest,limit):
    header=boot.signature(a,original)
    blob=a.Avb()._generate_vbmeta_blob(
            algorithm_name='SHA256_RSA4096',key_path=str(key),public_key_metadata_path=None,
            descriptors=descriptors,chain_partitions_use_ab=[],chain_partitions_do_not_use_ab=[],
            rollback_index=header.rollback_index,flags=0,rollback_index_location=header.rollback_index_location,
            props=[],props_from_file=[],kernel_cmdlines=[],setup_rootfs_from_kernel=None,
            ht_desc_to_setup=None,include_descriptors_from_image=[],signing_helper=None,signing_helper_with_files=None,
            release_string=None,append_to_release_string=None,required_libavb_version_minor=header.required_libavb_version_minor)
    hdr=boot.signature(a,blob)
    pub=pubkey(hdr,blob)
    check(pub==key.with_suffix('.avbpubkey').read_bytes() and len(blob)<=limit,'Key identity and metadata bounds')
    check((hdr.rollback_index,hdr.rollback_index_location)==(header.rollback_index,header.rollback_index_location),'Rollback parameters changed')
    put(dest,blob+bytes(limit-len(blob)))
    readback,_=boot.parse(a,dest)
    check(readback==blob,'Metadata readback')
    return pub
def seal(seq):
    check(re.fullmatch('NU17P[0-9]{2}',seq),'Phone build revision')
    job=d/seq
    check(job.resolve()==job and (job/'filesystem.json').is_file(),'Check the filesystem first')
    report=json.loads((job/'filesystem.json').read_bytes())
    selection=json.loads((job/'nu-product.json').read_bytes())
    check(seq==selection['version'] and selection['source'].endswith('/ 17174557'),'Room for a phone product')
    tool=w/'avbtool.py'
    a=boot.load(tool)
    chain=w/'signing/phone-system.pem'
    rootkey=w/'signing/phone-reference.pem'
    check(chain.is_file() and rootkey.is_file() and chain.resolve()==chain and rootkey.resolve()==rootkey,'Dedicated signing keys missing')
    stock_top,outer=boot.parse(a,stock/'vbmeta.img')
    stock_system,inner=boot.parse(a,stock/'vbmeta_system.img')
    check(boot.signature(a,stock_top).flags==0,'Expected signed reference')
    original=boot.signature(a,stock_system)
    link,=[p for p in outer if isinstance(p,a.AvbChainPartitionDescriptor) and p.partition_name=='vbmeta_system']
    check(link.public_key==pubkey(original,stock_system) and link.rollback_index_location==1 and link.flags==0,'Check original link')
    product=job/'product.img';n=report['bytes']
    check(product.resolve()==product and product.stat().st_nlink==1 and n%4096==0,'Unsafe partition')
    with product.open('rb') as r:
        check(hashregion(r,0,n)==report['sha256'] and readat(r,1024,4)==bytes.fromhex('e2e1f5e0'),'Check product integrity')
    def avb(*args):sp.run([sys.executable,'-IB',tool,*args],check=True,cwd=job,stdin=sp.DEVNULL,creationflags=sp.CREATE_NO_WINDOW)
    if product.stat().st_size==n:
        salt=hashlib.sha256(('nu_ OS ARM64 Cuttlefish product / '+selection['fingerprint']).encode()).hexdigest()
        avb('add_hashtree_footer','--image','product.img','--partition_name','product','--hash_algorithm','sha256','--salt',salt,'--do_not_generate_fec',
                '--prop','com.android.build.product.os_version:17','--prop','com.android.build.product.fingerprint:'+selection['fingerprint'],
                '--prop','com.android.build.product.security_patch:2026-12-05')
    _,new=boot.parse(a,product)
    tree,=[p for p in new if isinstance(p,a.AvbHashtreeDescriptor)]
    check(tree.image_size==n and tree.hash_algorithm=='sha256' and tree.flags==0 and len(tree.root_digest)==32,'Product verity')
    check({d.key:d.value for d in new if isinstance(d,a.AvbPropertyDescriptor)}=={
         'com.android.build.product.os_version':b'17','com.android.build.product.fingerprint':selection['fingerprint'].encode('utf-8'),
         'com.android.build.product.security_patch':b'2026-12-05'},'AVB product properties')
    def keep(x):return getattr(x,'partition_name','')!='product' and not getattr(x,'key','').startswith('com.android.build.product.')
    rest=[p for p in inner if keep(p)]
    check(len(inner)==len(rest)+4 and len(new)==4,'Only product metadata may change')
    # The unkeyed per-partition hashtree descriptor is authenticated in vbmeta_system.
    # Ask the official tools to rebuild the tree and compare every hash first.
    avb('verify_image','--image','product.img')
    link.public_key=signer(a,stock_system,rest+new,chain,job/'vbmeta_system.img',(stock/'vbmeta_system.img').stat().st_size)
    primary=signer(a,stock_top,outer,rootkey,job/'vbmeta.img',(stock/'vbmeta.img').stat().st_size)
    top,entries=boot.parse(a,job/'vbmeta.img')
    h=hashlib.sha256(top)
    original_links={}
    for i in entries:
        if not isinstance(i,a.AvbChainPartitionDescriptor):continue
        name=i.partition_name
        blob,des=boot.parse(a,(job if name=='vbmeta_system' else stock)/(name+'.img'))
        hdr=a.AvbVBMetaHeader(blob[:256])
        check(hdr.flags==0 and hdr.algorithm_type!=0 and a.verify_vbmeta_signature(hdr,blob) and pubkey(hdr,blob)==i.public_key,'Child trust anchor '+name)
        if name=='vbmeta_system':
            t,=[k for k in des if getattr(k,'partition_name','')=='product']
            check(t.encode()==tree.encode() and len(des)==len(inner),'Sealed product descriptor')
        h.update(blob)
        original_links[name]={'key_sha256':sha(i.public_key).hex(),'rollback_location':i.rollback_index_location,'size':len(blob)}
    check(len(original_links)==5,'Number of child partitions')
    size=product.stat().st_size
    lp,table=rewritten((stock/'lp.bin').read_bytes(),size)
    put(job/'lp.bin',lp)
    state=dict(filesystem=report,developer_root=sha(primary).hex(),children=original_links,verified_metadata_digest=h.hexdigest(),
               verity_root=tree.root_digest.hex(),product_size=size,product_sha256=boot.sha(product),verification_flags=0,logical_parts=table,
               vbmeta=boot.sha(job/'vbmeta.img'),vbmeta_system=boot.sha(job/'vbmeta_system.img'))
    put(job/'sealed.json',json.dumps(state,indent=2)+'\n')
    print('Verified both developer signatures, five child links and product hashtree',h.hexdigest(),flush=True)
if __name__=='__main__':seal(sys.argv[1])
