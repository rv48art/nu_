"""Read the mounted product using Linux and verify every file against the original manifest."""
import os,stat,sys,hashlib,tarfile,json
def entries(root):
 tree={}
 for here,dirs,files in os.walk(root):
    for path in [os.path.join(here,p) for p in dirs+files]+([here] if here==root else []):
        attrs={k:os.getxattr(path,k,follow_symlinks=False).hex() for k in os.listxattr(path,follow_symlinks=False)}
        s=os.lstat(path)
        key=path[len(root):] or '/'
        h=hashlib.file_digest(open(path,'rb'),'sha256').hexdigest() if stat.S_ISREG(s.st_mode) else os.readlink(path) if stat.S_ISLNK(s.st_mode) else None
        tree[key]=[s.st_mode,s.st_uid,s.st_gid,attrs,h,s.st_size]
 return tree
def verify(tree,expected):
 assert set(tree)==set(expected),(len(tree),len(expected),list(set(tree)^set(expected))[:5])
 errors=[]
 for key,v in expected.items():
    match=5 if stat.S_ISDIR(v[0]) else 6
    if tree[key][:match]!=v[:match]:errors.append((key,tree[key],v))
 if errors:raise ValueError(str(len(errors))+' mismatches '+str(errors[:2]))
 print('Product verified, including permissions, file hashes, links and SELinux attributes',len(tree),flush=True)
def dump(root,tree,device):
 with open(device,'wb',buffering=0) as raw:
  with tarfile.open(fileobj=raw,mode='w|',format=tarfile.PAX_FORMAT,bufsize=1024**2) as t:
    for key in sorted(tree):
        mode,uid,gid,attrs,h,n=tree[key]
        it=tarfile.TarInfo('.' if key=='/' else '.'+key)
        it.uid=uid;it.gid=gid;it.mtime=1230768000;it.mode=stat.S_IMODE(mode)
        it.pax_headers={'SCHILY.xattr.'+k:bytes.fromhex(v).decode('ascii') for k,v in attrs.items()}
        if stat.S_ISREG(mode):
            it.size=n
            with open(root+key,'rb') as r:t.addfile(it,r)
        elif stat.S_ISDIR(mode):it.type=tarfile.DIRTYPE;t.addfile(it)
        elif stat.S_ISLNK(mode):it.type=tarfile.SYMTYPE;it.linkname=h;t.addfile(it)
        else:raise ValueError('Node type '+key)
if __name__=='__main__':
 root=sys.argv[1]
 tree=entries(root)
 verify(tree,json.load(open(sys.argv[2])))
 if len(sys.argv)>3:
    assert sys.argv[3]=='/dev/vda' and open('/sys/block/vda/serial').read().strip()=='NU-RETURN'
    dump(root,tree,sys.argv[3])
