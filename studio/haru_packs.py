# SPDX-License-Identifier: GPL-3.0-or-later
"""Trusted optional Haru Studio packs. Never run a player from removable media."""
from dataclasses import dataclass
from contextlib import ExitStack
from pathlib import Path
import hashlib, os, re, shutil, stat, subprocess, sys, tempfile
import nu_language as nu

HERE=Path(__file__).resolve().parent
TABLE=HERE/'Games/Haru'
HOSTS={
    'win32':('Player.exe','game.exe','582330ed96d4981bc408e6db5cf2c46033c5e46c43254f229a6ab1ee1711f9eb',104544768),
    'linux':('Player.x86_64','game.x86_64','b82e14a8372e07ac58abf333459175bbe2c156e2c66258390dcc7adb4900a535',75827976)
}
@dataclass(frozen=True)
class Pack:
    key:str
    title:str
    edition:str
    size:int
    digest:str
    icon:str
    installed:int=0
    tree:str=""

def _check_path(p,*,folder=False):
    if (p.resolve()!=p or p.is_symlink() or
        getattr(p.lstat(),'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT or
        not (p.is_dir() if folder else p.is_file())):
        raise OSError('Choose a local folder without links or shortcuts.')
    return p

def catalogue(folder=TABLE):
    if not (folder/'Collection.nu').is_file():return {}
    source=_check_path(folder/'Collection.nu').read_text('utf8')
    data=nu.Session(nu.unpack(nu.compile_text(source,{}))).event(0)
    if not data or len(data)%6 or len(data)>600:raise ValueError('Check the game list.')
    result={}
    for i in range(0,len(data),6):
        key,title,edition,size,digest,icon=data[i:i+6]
        if (not re.fullmatch(r'[a-z][a-z0-9-]{0,62}',key) or key in result or
            not re.fullmatch(r'[a-f0-9]{64}',digest) or
            not re.fullmatch(r'[a-f0-9]{64}\.(?:svg|png)',icon) or
            not str(size).isdecimal() or not 1<=int(size)<=8*1024**3 or
            any(not isinstance(s,str) or not s.isprintable() or not 1<=len(s)<=72 for s in (title,edition))):
            raise ValueError('Check the game list.')
        result[key]=Pack(key,title,edition,int(size),digest,icon)
    import haru_runtime
    extra=haru_runtime.catalogue(folder)
    if result.keys() & extra.keys():raise ValueError('Duplicate game.')
    result.update(extra)
    return result

def _directory(item,cache):
    return cache/(item.key+'-'+item.digest[:16])

def cached(item,cache):
    if item.installed:
        import haru_runtime
        return (_directory(item,cache)/haru_runtime.entry(item.key)).is_file()
    return (_directory(item,cache)/'game.pck').is_file()

def locate():
    candidates=[HERE.parent.parent/'Haru Games',HERE.parent/'Haru Games']
    if sys.platform=='linux':candidates.append(Path.home()/'Haru Games')
    return next((d for d in candidates if (d/'packs').is_dir()),None)

def _check_private(d):
    _check_path(d,folder=True)
    s=d.stat()
    if os.name=='posix' and (s.st_uid!=os.geteuid() or stat.S_IMODE(s.st_mode)&0o022):
        raise OSError('Use your private game folder.')

def _stream(p,writer,size,want,advance):
    h=hashlib.sha256()
    if _check_path(p).stat().st_size!=size:raise OSError('Check the size of '+p.name)
    with p.open('rb') as f:
        remaining=size
        while remaining:
            block=f.read(min(2<<20,remaining))
            if not block:raise OSError('Incomplete copy of '+p.name)
            if writer:writer.write(block)
            h.update(block)
            advance(len(block))
            remaining-=len(block)
        if f.read(1) or h.hexdigest()!=want:
            raise OSError('Check the original copy of '+p.name)

def stage(item,cache,source=None,progress=None):
    """Select the pinned player, copy to private storage, check both on every launch."""
    if sys.platform not in HOSTS:raise OSError('Use an x64 Windows or Linux computer.')
    if item.installed:
        import haru_runtime
        return haru_runtime.stage(item,cache,source,progress)
    player,name,sha,host_size=HOSTS[sys.platform]
    files=((player,name,sha,host_size),('packs/'+item.key+'.pck','game.pck',item.digest,item.size))
    if (not re.fullmatch(r'[a-z][a-z0-9-]{0,62}',item.key) or
        not re.fullmatch(r'[a-f0-9]{64}',item.digest) or not 1<=item.size<=8*1024**3):
        raise ValueError('Invalid pack')
    if not cache.is_absolute() or cache.resolve()!=cache:raise OSError('Choose private storage without links.')
    cache.mkdir(mode=0o700,parents=True,exist_ok=True)
    _check_private(cache)
    target=_directory(item,cache)
    new=not os.path.lexists(target)
    done=0
    total=(host_size+item.size)*(2 if new else 1)
    def advance(n):
        nonlocal done
        done+=n
        if progress:progress(done,total)
    if new:
        if source is None:raise FileNotFoundError('Choose the Haru Games folder in your release.')
        _check_path(source,folder=True)
        _check_path(source/'packs',folder=True)
        if shutil.disk_usage(cache).free<host_size+item.size+(96<<20):
            raise OSError('Free some storage for the game first.')
    with ExitStack() as stack:
        build=target
        if new:
            work=Path(stack.enter_context(tempfile.TemporaryDirectory(dir=cache,prefix='.import-')))
            build=work/'ready'
            build.mkdir(mode=0o700)
            for original,dest,pin,size in files:
                with (build/dest).open('xb') as f:
                    _stream(source/original,f,size,pin,advance)
                    f.flush()
                    os.fsync(f.fileno())
            if os.name=='posix':(build/name).chmod(0o700)
        _check_private(build)
        if {f.name for f in build.iterdir()}!={name,'game.pck'}:
            raise OSError('Unexpected files in the play folder. Check your game cache.')
        for _,dest,pin,size in files:
            _stream(build/dest,None,size,pin,advance)
        if new:
            if os.path.lexists(target):raise OSError('Another copy just completed. Try Play again.')
            build.rename(target)
    _check_private(target)
    return _check_path(target/name)

def run(path):
    _check_private(path.parent)
    _check_path(path)
    if path.name!=HOSTS[sys.platform][1]:
        import haru_runtime
        item=haru_runtime.catalogue(TABLE).get(path.stem)
        if not item or path.name!=haru_runtime.entry(item.key) or path.parent!=_directory(item,path.parent.parent):
            raise ValueError('Unexpected player')
        _check_private(path.parent/haru_runtime.data_dir())
    else:_check_path(path.parent/'game.pck')
    return subprocess.Popen([path],cwd=path.parent,stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
