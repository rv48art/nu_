# SPDX-License-Identifier: GPL-3.0-or-later
"""Checked, self-contained nu_ bundles for the two C# games.
Only installed catalogue pins authorize an import. Plain ZIP viewing in Files never runs a game.
"""
from pathlib import Path
import hashlib, json, os, re, shutil, sys, tempfile, zipfile
import nu_file, nu_language as nu
import haru_packs as game

TARGETS={'win32':('Windows','exe','windows'),'linux':('Linux','x86_64','linuxbsd')}
IDS={'paradise-globe-steward','common-ground-steward'}
LIMIT=768<<20
HEX=re.compile('[a-f0-9]{64}')

def entry(key,host=None):
    if key not in IDS:raise ValueError('Unknown edition')
    return key+'.'+TARGETS[host or sys.platform][1]

def data_dir(host=None):
    return 'data_ParadiseGlobe_'+TARGETS[host or sys.platform][2]+'_x86_64'

def member(rel,key,host=None):
    if rel!=entry(key,host):
        folder,sep,leaf=rel.partition('/')
        if (folder!=data_dir(host) or not sep or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_+.-]{0,135}',leaf) is None
            or leaf.endswith('.') or not (leaf=='createdump' or leaf.endswith(('.dll','.exe','.json','.so','.so.sig','.so.pem')))):
            raise ValueError('Unexpected game file')
        if re.fullmatch(r'(?i:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])',leaf.split('.')[0]):raise ValueError('Invalid file name')
    return rel

def fingerprint(rows):
    return hashlib.sha256(json.dumps(sorted(rows),ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest()

def content(file,advance):
    h=hashlib.sha256()
    size=0
    with game._check_path(file).open('rb') as f:
        while b:=f.read(1<<20):
            size+=len(b)
            if size>LIMIT:raise ValueError('File exceeds game limits.')
            h.update(b)
            advance(len(b))
    return size,h.hexdigest()

def inspect(root,key,host,advance,*,original=False):
    """Fingerprint the entire runnable tree including the executable and library names."""
    game._check_path(root,folder=True)
    data=data_dir(host)
    directory=game._check_path(root/data,folder=True)
    exe=game._check_path(root/entry(key,host))
    if {a.name for a in root.iterdir()}!={exe.name,data}:raise ValueError('Unexpected game folder contents.')
    rows=[]
    total=0
    for p in (exe,*directory.iterdir()):
        if original and p.name=='ParadiseGlobe.pdb':continue
        rel=member(p.relative_to(root).as_posix(),key,host)
        size,digest=content(p,advance)
        total+=size
        rows.append((rel,size,digest))
        if total>LIMIT or len(rows)>384:raise ValueError('Check the game size.')
    if len({r[0].lower() for r in rows})!=len(rows):raise ValueError('Duplicate game file.')
    return rows

def catalogue(folder):
    if sys.platform not in TARGETS:return {}
    index=folder/('Steward-'+TARGETS[sys.platform][0]+'.nu')
    if not index.is_file():return {}
    source=game._check_path(index).read_text('utf8')
    data=nu.Session(nu.unpack(nu.compile_text(source,{}))).event(0)
    if not data or len(data)%8 or len(data)>16:raise ValueError('Check the Steward list.')
    result={}
    for i in range(0,len(data),8):
        key,title,note,size,digest,icon,installed,index_hash=data[i:i+8]
        if (key not in IDS or key in result or not HEX.fullmatch(digest) or not HEX.fullmatch(index_hash)
            or not re.fullmatch('[a-f0-9]{64}[.]png',icon)
            or any(not isinstance(s,str) or not s.isprintable() or not 1<=len(s)<=72 for s in (title,note))
            or any(type(n)!=int or not 0<n<=LIMIT for n in (size,installed))):
            raise ValueError('Check the Steward list.')
        result[key]=game.Pack(key,title,note,size,digest,icon,installed,index_hash)
    return result

def unpack(source,build,item,advance):
    """Only uncompressed ZIP records in a hash-pinned .nufile from the installed list."""
    host=sys.platform
    data=data_dir()
    with zipfile.ZipFile(source,'r') as z:
        records=z.infolist()
        if not 2<=len(records)<=384:raise ValueError('Check the number of game files.')
        seen=set()
        total=0
        for line in records:
            key=member(line.filename,item.key)
            if (line.orig_filename!=key or key.lower() in seen or line.compress_type!=zipfile.ZIP_STORED
                or line.file_size!=line.compress_size or line.flag_bits&1 or line.is_dir() or line.extra
                or line.external_attr>>28!=8):
                raise ValueError('Unexpected entry in game package.')
            total+=line.file_size
            seen.add(key.lower())
        if total!=item.installed or entry(item.key) not in seen:raise ValueError('Check installed game size.')
        (build/data).mkdir(mode=0o700)
        for line in records:
            out=build/line.filename
            copied=0
            with z.open(line) as src,out.open('xb') as f:
                while b:=src.read(1<<20):
                    f.write(b)
                    copied+=len(b)
                    advance(len(b))
            if copied!=line.file_size:raise ValueError('Incomplete game file.')
            if host=='linux':out.chmod(0o700 if out.name in (entry(item.key),'createdump') else 0o600)

def stage(item,cache,source,progress):
    if catalogue(game.TABLE).get(item.key)!=item:raise ValueError('Check the installed game list.')
    if not cache.is_absolute() or cache.resolve()!=cache:raise OSError('Choose a local game folder without links.')
    cache.mkdir(mode=0o700,parents=True,exist_ok=True)
    game._check_private(cache)
    target=game._directory(item,cache)
    new=not os.path.lexists(target)
    done=0
    total=(item.size+3*item.installed) if new else item.installed
    def advance(n):
        nonlocal done
        done+=n
        if progress:progress(min(done,total),total)
    def verify(path):
        game._check_private(path)
        game._check_private(path/data_dir())
        rows=inspect(path,item.key,sys.platform,advance)
        if sum(r[1] for r in rows)!=item.installed or fingerprint(rows)!=item.tree:
            raise OSError('A game or runtime file changed. Check your game cache.')
    if new:
        if source is None:raise FileNotFoundError('Choose Haru Games in your release.')
        game._check_path(source,folder=True)
        folder=game._check_path(source/'Steward'/TARGETS[sys.platform][0],folder=True)
        original=folder/(item.key+'.nufile')
        if shutil.disk_usage(cache).free<item.size+2*item.installed+(98<<20):raise OSError('Free storage for the temporary copy first.')
        with tempfile.TemporaryDirectory(dir=cache,prefix='.import-') as w:
            work=Path(w)
            build=work/'ready'
            build.mkdir(mode=0o700)
            local=work/'game.nufile'
            with local.open('xb') as f:game._stream(original,f,item.size,item.digest,advance)
            archive=work/'game.zip'
            previous=0
            def decode_progress(n,size):
                nonlocal previous
                if size>item.installed+(1<<20):raise ValueError('Invalid game archive size.')
                count=min(n,item.installed)
                advance(count-previous)
                previous=count
            with local.open('rb') as src,archive.open('xb') as dst:
                info=nu_file.decode(src,dst,suffix='nufile',max_size=LIMIT,progress=decode_progress)
            if info.ext!='zip' or info.title!=item.key:raise ValueError('Check the edition.')
            unpack(archive,build,item,advance)
            verify(build)
            if os.path.lexists(target):raise OSError('Another copy just completed. Try Play again.')
            build.rename(target)
    else:verify(target)
    game._check_private(target)
    return game._check_path(target/entry(item.key))
