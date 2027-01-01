"""Run the pinned AOSP avbtool with larger ordinary file buffers on USB.

This keeps the upstream signature and verification code intact. The only change
is the Python I/O buffer size for the three whole, raw phone images.
"""
import builtins,hashlib,os,runpy,sys
from pathlib import Path
w=Path(os.environ['NU_WORK'])
pin='e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b'
names={'product.img','system_ext.img','system.img'}
def main():
    source=w/'avbtool.py'
    if source.resolve()!=source or hashlib.sha256(source.read_bytes()).hexdigest()!=pin:
        raise ValueError('Check AOSP avbtool version')
    args=sys.argv[1:]
    if args[:1] not in (['add_hashtree_footer'],['verify_image']) or args[1:2]!=['--image'] or args[2] not in names:
        raise ValueError('Expected an Android system partition')
    target=Path.cwd()/args[2]
    if target.resolve()!=target or not target.is_file() or target.stat().st_nlink!=1:
        raise ValueError('Use one local image')
    def buffered(path,mode='r',*args,**kwargs):
        if not (args or kwargs) and mode in ('rb','r+b') and Path(path).absolute()==target:
            return builtins.open(path,mode,buffering=8*1024*1024)
        return builtins.open(path,mode,*args,**kwargs)
    runpy.run_path(str(source),run_name='__main__',init_globals={'open':buffered})
if __name__=='__main__':main()
