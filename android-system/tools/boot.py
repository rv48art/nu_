"""Sign our AOSP-derived emulator product with the Android Open Source Project AVB tools."""
from pathlib import Path
import os,hashlib,sys,struct,subprocess
from layout import MiB,read_layout,readat,check
def sha(f):
    with f.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()
def load(tool):
    check(sha(tool)=='e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b','Android AVB tools changed')
    sys.path.insert(0,str(tool.parent))
    import avbtool as a
    check(Path(a.__file__).resolve()==tool.resolve(),'Unexpected tool path')
    return a
def signature(a,blob):
    hdr=a.AvbVBMetaHeader(blob[:256])
    check(hdr.flags==0 and hdr.algorithm_type==2 and a.verify_vbmeta_signature(hdr,blob),'Signed VBMeta check failed')
    return hdr
def system_chain(a,source):
    with source.open('rb') as f:
        parts,_=read_layout(f)
        start,n=parts['system']
        foot=a.AvbFooter(readat(f,2*MiB+start+n-64,64))
        check(foot.vbmeta_offset+foot.vbmeta_size<n and foot.vbmeta_size<65536,'Chain metadata')
        chain=readat(f,2*MiB+start+foot.vbmeta_offset,foot.vbmeta_size)
        hdr=a.AvbVBMetaHeader(chain[:256])
        check(hdr.flags==0 and hdr.algorithm_type!=0 and a.verify_vbmeta_signature(hdr,chain),'AOSP system chain signature')
        off=hdr.SIZE+hdr.authentication_data_block_size+hdr.public_key_offset
        return chain,chain[off:off+hdr.public_key_size]
def parse(a,src):
    image=a.ImageHandler(str(src),read_only=True)
    foot,hdr,desc,sz=a.Avb()._parse_image(image)
    offset=foot.vbmeta_offset if foot else 0
    size=hdr.SIZE+hdr.authentication_data_block_size+hdr.auxiliary_data_block_size
    image.seek(offset);blob=image.read(size)
    return blob,desc
def initial(a,reference,original):
    blob,desc=parse(a,original)
    h=signature(a,blob)
    from asset_paths import x86
    chain,pub=system_chain(a,x86(reference))
    check(len(chain)+len(blob)==6720 and hashlib.sha256(blob+chain).hexdigest()=='8fb4071aafc5a55285e48da64a6a1a415259415673936b4e891aa51063693de2','Stock vbmeta digest')
    link,=[p for p in desc if isinstance(p,a.AvbChainPartitionDescriptor)]
    check(link.partition_name=='system' and link.public_key==pub and link.rollback_index_location==1,'System signing key')
    return h,desc,chain
def seal(tool,reference,original,product,signing,fp):
    a=load(tool)
    h,desc,chain=initial(a,reference,original)
    v=a.Avb()
    n=product.stat().st_size
    check(n%4096==0,'Unaligned filesystem')
    with product.open('rb') as f:
        check(readat(f,1080,2)==b'\x53\xef' and int.from_bytes(readat(f,1028,4),'little')*4096==n,'Expected complete new EXT4 product')
    salt=hashlib.sha256(('nu_ OS Goldfish product / '+fp).encode()).hexdigest()
    cmd=[sys.executable,'-IB',str(tool),'add_hashtree_footer','--image',str(product),'--partition_name','product','--hash_algorithm','sha256','--salt',salt,'--do_not_generate_fec',
        '--prop','com.android.build.product.os_version:17','--prop','com.android.build.product.fingerprint:'+fp,'--prop','com.android.build.product.security_patch:2026-11-05']
    subprocess.run(cmd,check=True)
    new,add=parse(a,product)
    tree,=[p for p in add if isinstance(p,a.AvbHashtreeDescriptor)]
    check(tree.image_size==n and tree.hash_algorithm=='sha256' and tree.flags==0 and len(tree.root_digest)==32,'Product verity')
    # Sign one new top-level image, retaining all unrelated reference descriptors.
    def keep(d):
        if isinstance(d,a.AvbPropertyDescriptor):return not d.key.startswith('com.android.build.product.')
        return getattr(d,'partition_name','')!='product'
    inherited=[d for d in desc if keep(d)]
    check(len(desc)==len(inherited)+4 and len(add)==4,'Unexpected product descriptor list')
    blob=v._generate_vbmeta_blob(
            algorithm_name='SHA256_RSA4096',key_path=str(signing),public_key_metadata_path=None,
            descriptors=inherited+add,chain_partitions_use_ab=[],chain_partitions_do_not_use_ab=[],
            rollback_index=h.rollback_index,flags=0,rollback_index_location=h.rollback_index_location,
            props=[],props_from_file=[],kernel_cmdlines=[],setup_rootfs_from_kernel=None,
            ht_desc_to_setup=None,include_descriptors_from_image=[],signing_helper=None,signing_helper_with_files=None,
            release_string=None,append_to_release_string=None,required_libavb_version_minor=h.required_libavb_version_minor)
    hdr=signature(a,blob)
    off=hdr.SIZE+hdr.authentication_data_block_size+hdr.public_key_offset
    pub=blob[off:off+hdr.public_key_size]
    check(pub==signing.with_suffix('.avbpubkey').read_bytes(),'Signing key mismatch')
    values=['androidboot.vbmeta.size='+str(len(blob)+len(chain)),'androidboot.vbmeta.hash_alg=sha256','androidboot.vbmeta.digest='+hashlib.sha256(blob+chain).hexdigest()]
    text='# '+' '.join(values)+'\nmajor_version: 2\n'+''.join('param: "'+s+'"\n' for s in values)
    print('Signed',values[0],values[2],flush=True)
    return blob,text,{'key':hashlib.sha256(pub).hexdigest(),'root':tree.root_digest.hex(),'verity':tree.hash_algorithm,'verified':True,'digest':values[2].split('=')[1]}
