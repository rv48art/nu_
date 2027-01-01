"""Encrypted folder snapshots; regular files and directories only."""
import argparse, getpass, os, shutil, stat, tarfile, tempfile, ctypes, errno
from pathlib import Path, PurePosixPath
import vault, patternkey
MAX_FILES=100000
MAX_BYTES=1024**4

class GuardedReader:
    def __init__(self, stream, guard): self.stream, self.guard = stream, guard
    def read(self, size):
        if self.guard: self.guard()
        return self.stream.read(size)

def seal(source,destination,key,*,guard=None):
    if os.name != 'posix':
        raise NotImplementedError('Folder snapshots require POSIX file operations')
    if guard: guard()
    root=Path(source).resolve(); dest=Path(destination).resolve()
    if not root.is_dir() or root in dest.parents: raise ValueError('invalid source or destination')
    # Compute exact PAX TAR length from metadata, then stream directly to HPV1.
    entries=[]; total=0; length=0
    with tarfile.open(fileobj=__import__('io').BytesIO(),mode='w',format=tarfile.PAX_FORMAT) as t:
        for p in sorted(root.rglob('*')):
            if guard: guard()
            st=p.lstat()
            if not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)): raise ValueError('unsupported file type')
            info=t.gettarinfo(str(p),arcname=p.relative_to(root).as_posix())
            if not (info.isdir() or info.isreg()): raise ValueError('unsupported archive member')
            total+=info.size
            if len(entries)>=MAX_FILES or total>MAX_BYTES: raise ValueError('snapshot limit')
            length+=len(info.tobuf(tarfile.PAX_FORMAT,t.encoding,t.errors))+((info.size+511)//512)*512
            entries.append((p,info))
    length=((length+1024+10239)//10240)*10240
    def write_tar(out):
        with tarfile.open(fileobj=out,mode='w|',format=tarfile.PAX_FORMAT) as t:
            for p,info in entries:
                if guard: guard()
                if info.isdir(): t.addfile(info)
                else:
                    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
                    with os.fdopen(fd,'rb') as src:
                        st=os.fstat(src.fileno())
                        if not stat.S_ISREG(st.st_mode) or st.st_size!=info.size: raise ValueError('source changed')
                        t.addfile(info,GuardedReader(src,guard))
    vault.seal_writer(dest,key,length,write_tar,guard=guard)

def unlock(source,destination,key,*,guard=None,recovery_secret=None):
    if os.name != 'posix':
        raise NotImplementedError('Folder recovery requires POSIX file locks')
    import recovery_stage, recovery_records
    if guard: guard()
    dest=Path(destination).absolute()
    if os.path.lexists(dest): raise FileExistsError(dest)
    with (recovery_stage.staging(dest.parent) if recovery_secret is None else recovery_records.staging(dest.parent,recovery_secret)) as tmp:
        stage=Path(tmp)/'tree'; stage.mkdir(mode=0o700)
        count=total=0; seen=set()
        with open(source,'rb') as encrypted:
            reader=vault.PlainReader(encrypted,key,guard)
            with tarfile.open(fileobj=reader,mode='r|') as t:
                for m in t:
                    if guard: guard()
                    p=PurePosixPath(m.name); count+=1; total+=m.size
                    if count>MAX_FILES or total>MAX_BYTES or m.size<0: raise ValueError('snapshot limit')
                    if p.is_absolute() or not p.parts or '..' in p.parts or '\\' in m.name or p in seen or not (m.isdir() or m.isreg()): raise ValueError('unsafe archive member')
                    seen.add(p); target=stage.joinpath(*p.parts)
                    if m.isdir(): target.mkdir(parents=True,exist_ok=True,mode=0o700)
                    else:
                        target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                        with t.extractfile(m) as src, target.open('xb') as out: shutil.copyfileobj(GuardedReader(src,guard),out,vault.CHUNK)
                        target.chmod(0o600)
            reader.finish()
        # Publish the complete tree in one Linux no-replace rename.
        if guard: guard()
        sync_tree(stage, guard)
        sync_directory(stage.parent)
        if guard: guard()
        publish_tree(stage, dest)
        sync_directory(dest.parent)
        sync_directory(stage.parent)
        # Publication has occurred; a later fsync error means durability is uncertain.

def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

def sync_tree(root, guard=None):
    """Synchronise regular files and directories bottom-up before publication."""
    for directory, dirs, files in os.walk(root, topdown=False, followlinks=False):
        for name in files:
            if guard: guard()
            fd = os.open(Path(directory)/name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode): raise ValueError('unsafe staging file')
                os.fsync(fd)
            finally: os.close(fd)
        if guard: guard()
        sync_directory(directory)

def publish_tree(stage, dest):
    libc = ctypes.CDLL(None, use_errno=True)
    rename = getattr(libc, 'renameat2', None)
    if rename is None:
        raise OSError(errno.ENOSYS, 'atomic no-replace rename unavailable')
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(stage), -100, os.fsencode(dest), 1):
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(dest))

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('action',choices=['seal','unlock']); p.add_argument('credential'); p.add_argument('source'); p.add_argument('destination'); a=p.parse_args()
    key=patternkey.unwrap(patternkey.load(a.credential),getpass.getpass('Credential password: '))
    (seal if a.action=='seal' else unlock)(a.source,a.destination,key)
if __name__=='__main__': main()
