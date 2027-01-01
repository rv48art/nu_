#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install a narrowly selected set of verified Cisco Talos LTS files without package hooks."""
from pathlib import Path
import socket, stat
import argparse, datetime as dt, hashlib, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile, time
ROOT=Path('/var/lib/nu-engine')
DB=Path('/var/lib/nu-definitions')
CURRENT=ROOT/'current'
KEY=Path('/usr/share/nu-os/guard/cisco-talos.gpg')
KEYHASH='8caffabffbc85f12e145c9bb69b704369d7731c98d751ac123edc130c00d81b5'
SIGNER='5BADCA2665EF59DCF8A23D8B707F0DB480836771'
VERSION='1.4.7'
PIN='3bbb8ac72e9f9238d51ec6d52d8c34ab78967061ce6d15908fcbe4c4fb2bea3a'
SERIES='1.4.'
PROGRAMS={'bin/clamdscan','bin/clamscan','bin/freshclam','bin/sigtool','sbin/clamd','sbin/clamonacc'}
LIBS={'libclamav.so.12','libfreshclam.so.3','libclammspack.so.0'}
LIMIT=150000000
INDEX='https://api.github.com/repos/Cisco-Talos/clamav/releases?per_page=40'
VENDOR='https://www.clamav.net/downloads/production/'
CHECKS=['nu-scanner.service','nu-watch.service']
def guard(ok,detail):
    if not ok:raise ValueError(detail)
def digest(path):
    with path.open('rb') as raw:return hashlib.file_digest(raw,'sha256').hexdigest()
def patch(v):
    guard(re.fullmatch(r'1\.4\.[1-9][0-9]{0,3}',v) is not None,'Only stable 1.4 LTS updates are supported')
    return int(v.split('.')[-1])
def name(version):
    patch(version);return 'clamav-'+version+'.linux.x86_64.deb'
def validate(pkg,sig,version,expected):
    guard(pkg.name==name(version) and pkg.stat().st_size<=LIMIT and sig.stat().st_size<=16384,'Wrong package')
    guard(digest(KEY)==KEYHASH and digest(pkg)==expected,'Wrong signing key or package hash')
    result=subprocess.run(['/usr/bin/gpgv','--keyring',KEY,'--status-fd','1',sig,pkg],capture_output=True,timeout=40)
    good=[s.split() for s in result.stdout.decode('utf8','replace').splitlines() if s.startswith('[GNUPG:] VALIDSIG ')]
    guard(not any(bad in result.stdout for bad in (b'EXPKEYSIG',b'REVKEYSIG',b'EXPSIG',b'BADSIG',b'ERRSIG')) and result.returncode==0 and len(good)==1 and good[0][2]==SIGNER and good[0][-1]==SIGNER,
          'Talos signature failed. Retain the previous engine and review the vendor key.')
    fields=subprocess.check_output(['/usr/bin/dpkg-deb','-f',pkg,'Package','Version','Architecture'],text=True,timeout=30)
    info=dict(v.split(': ',1) for v in fields.splitlines())
    guard(info.get('Package')=='clamav' and info.get('Architecture')=='amd64' and
          re.fullmatch(re.escape(version)+r'-[0-9]+',info.get('Version','')),'Unexpected package metadata')
    print('Verified Talos signature and independent SHA-256 for',pkg.name,flush=True)
def extract(pkg,dest):
    """No unrar, package maintainer scripts, symlinks, archive ownership or archive file modes."""
    want=set(PROGRAMS)|{'lib/'+lib for lib in LIBS}
    with pkg.open('rb') as raw:
        guard(raw.read(8)==b'!<arch>\n','Bad package header')
        while head:=raw.read(60):
            guard(len(head)==60 and head[58:]==bytes([96,10]),'Truncated package')
            length=int(head[48:58].strip())
            guard(0<=length<=LIMIT,'Invalid package size')
            if head[:16].startswith(b'data.tar.'):break
            raw.seek(length+length%2,1)
        else:raise ValueError('Missing payload')
        with tarfile.open(fileobj=raw,mode='r|*') as tar:
            for m in tar:
                if not m.isfile():continue
                path=m.name.removeprefix('./').removeprefix('usr/local/')
                candidate=None
                if path in PROGRAMS:candidate=path
                else:
                    for lib in LIBS:
                        if re.fullmatch('lib/'+re.escape(lib)+r'(?:\.[0-9]+){0,3}',path):candidate='lib/'+lib
                if candidate is None:continue
                guard(candidate in want and 0<m.size<90000000,'Duplicate or too large')
                out=dest/candidate
                out.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
                out.parent.chmod(0o755)
                with tar.extractfile(m) as source,out.open('xb') as f:
                    header=source.read(20)
                    guard(header.startswith(b'\x7fELF\x02\x01') and header[18:20]==b'>\0','Wrong binary type')
                    f.write(header);shutil.copyfileobj(source,f,1024*1024)
                out.chmod(0o755 if candidate in PROGRAMS else 0o644)
                want.remove(candidate)
    guard(not want,'Missing engine files '+str(sorted(want)))
    (dest/'hashes.json').write_text(json.dumps({f.relative_to(dest).as_posix():digest(f) for f in dest.glob('*/*') if f.is_file()},sort_keys=True)+'\n')
    (dest/'hashes.json').chmod(0o644)
def checkfiles(folder):
    guard(folder.parent==ROOT and patch(folder.name)>=patch(VERSION),'Unexpected directory')
    def owner(path,directory):
        attr=path.lstat()
        guard((stat.S_ISDIR if directory else stat.S_ISREG)(attr.st_mode) and not
              (attr.st_uid or attr.st_gid or attr.st_mode & 0o022),'Unexpected permissions or owner')
    for base in (ROOT,folder,folder/'bin',folder/'lib',folder/'sbin'):owner(base,True)
    owner(folder/'hashes.json',False)
    manifest=json.loads((folder/'hashes.json').read_text())
    guard(set(manifest)==PROGRAMS|{'lib/'+f for f in LIBS},'Engine inventory mismatch')
    for rel,sha in manifest.items():
        path=folder/rel
        owner(path,False)
        guard(path.is_file() and not path.is_symlink() and digest(path)==sha,'Unexpected engine file')
def atomic_json(path,what):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(what,sort_keys=True)+'\n')
    tmp.chmod(0o644);os.replace(tmp,path)
def select(dest):
    guard(dest.parent==ROOT and patch(dest.name)>=patch(VERSION),'Unsupported engine path')
    temp=ROOT/'activating'
    temp.unlink(missing_ok=True)
    temp.symlink_to(dest.name);os.replace(temp,CURRENT)
def validate_runtime(dest,strict=False):
    def as_scanner(cmd,*args):
        env=['/usr/bin/setpriv','--reuid=nuav','--regid=nuav','--clear-groups','--no-new-privs','/usr/bin/env','-i','PATH=/usr/bin:/bin',
             'LC_ALL=C','LD_LIBRARY_PATH='+str(dest/'lib')]
        return subprocess.check_output([*env,dest/'bin'/cmd,*args],text=True,timeout=160,stdin=subprocess.DEVNULL)
    v=as_scanner('clamscan','--version','--database='+str(DB))
    guard(v.startswith('ClamAV '+dest.name+'/'),'Incorrect engine version or missing daily database')
    if strict:
        for filename in ['main.cvd','daily.cvd','bytecode.cvd']:
            out=as_scanner('sigtool','--info='+str(DB/filename))
            guard('Verification OK' in out,'Bad initial CVD')
            print(filename,'verified',flush=True)
    as_scanner('clamscan','--official-db-only=yes','--database='+str(DB),'--no-summary','/etc/debian_version')
    print(v.strip(),'passed clean control',flush=True)
def install(folder,version,expected,first=False):
    pkg=folder/name(version);sig=folder/(pkg.name+'.sig')
    validate(pkg,sig,version,expected)
    target=ROOT/version
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='.stage-') as src:
        temp=Path(src)
        extract(pkg,temp)
        temp.chmod(0o755)
        if target.exists():
            guard(not target.is_symlink() and (target/'hashes.json').read_bytes()==(temp/'hashes.json').read_bytes(),'Version collision')
        else:temp.rename(target)
    checkfiles(target);validate_runtime(target,first)
    if first:select(target);return
    old=CURRENT.resolve(strict=True)
    guard(patch(target.name)>patch(old.name),'Refusing engine rollback')
    try:
        select(target)
        subprocess.run(['/usr/bin/systemctl','restart',*CHECKS],timeout=240,check=True)
        # A Type=exec unit can start before its engine has loaded the signatures.
        deadline=time.monotonic()+210
        while time.monotonic()<deadline:
            try:
                with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
                    conn.settimeout(4)
                    conn.connect('/run/nu-guard/clamd.sock')
                    conn.sendall(b'zVERSION\0')
                    ready=conn.recv(512).startswith(('ClamAV '+version+'/').encode())
                pid=subprocess.check_output(['/usr/bin/systemctl','show','-p','MainPID','--value','nu-watch.service'],
                                    text=True,timeout=5).strip()
                if ready and pid.isdigit() and Path('/proc',pid,'comm').read_text().strip()=='clamonacc':break
            except OSError:pass
            time.sleep(2)
        else:raise RuntimeError('Updated services did not become ready')
        for service in CHECKS:
            subprocess.run(['/usr/bin/systemctl','is-active','--quiet',service],timeout=10,check=True)
    except Exception:
        select(old)
        subprocess.run(['/usr/bin/systemctl','restart',*CHECKS],timeout=240)
        raise
    print('Switched to',version,'retained',old.name,flush=True)
def newer(releases):
    choices={}
    guard(isinstance(releases,list) and len(releases)<=40,'Release feed format')
    for entry in releases:
        if not isinstance(entry,dict) or entry.get('draft') is not False or entry.get('prerelease') is not False:continue
        matched=re.fullmatch(r'clamav-(1\.4\.[1-9][0-9]{0,3})',str(entry.get('tag_name','')))
        if not matched:continue
        version=matched[1]
        if patch(version)<patch(VERSION):continue
        basename=name(version)
        assets={s.get('name'):s for s in entry.get('assets',[]) if isinstance(s,dict)}
        if basename not in assets or basename+'.sig' not in assets:continue
        expected={}
        for filename,limit in [(basename,LIMIT),(basename+'.sig',16384)]:
            item=assets[filename];value=str(item.get('digest'))
            guard(re.fullmatch(r'sha256:[a-f0-9]{64}',value) and 0<int(item['size'])<=limit,'Missing independent release digests')
            expected[filename]=(value[7:],int(item['size']))
        choices[version]=expected
    guard(choices,'No stable LTS release visible. Review the support window.')
    latest=max(choices,key=patch)
    return latest,choices[latest]
def retrieve(url,limit):
    # The unprivileged downloader has no write access to installed engine files.
    cmd=['/usr/bin/setpriv','--reuid=nuget','--regid=nuget','--clear-groups','--no-new-privs','/usr/bin/env','-i','PATH=/usr/bin:/bin','LC_ALL=C',
         '/usr/bin/curl','-q','--fail','--silent','--show-error','--proto','=https','--proto-redir','=https',
         '--max-redirs','4','--location','--connect-timeout','20','--max-time','260','--max-filesize',str(limit),
         '--user-agent','nu-Guard-LTS/0.2',url]
    # Retry only temporary transport failures. A new process discards each partial body.
    # The second transfer can use HTTP/1.1 through a proxy that cancels HTTP/2 streams.
    deadline=time.monotonic()+274
    for attempt in range(3):
        try:
            request=cmd if attempt==0 else cmd[:-1]+['--http1.1',url]
            raw=subprocess.check_output(request,timeout=max(1,deadline-time.monotonic()),stdin=subprocess.DEVNULL)
            guard(0<len(raw)<=limit,'Download size')
            return raw
        except subprocess.CalledProcessError as error:
            if (error.returncode not in {5,6,7,16,18,28,52,55,56,92}
                    or attempt==2 or deadline-time.monotonic()<30):raise
            print('Temporary network error. Retrying authenticated download.',flush=True)
            time.sleep(3*(attempt+1))
    raise RuntimeError('No verified response')
def upgrade():
    guard(time.time()<1804949514,'Review the pinned Talos key and its expiry before further engine updates')
    old=CURRENT.resolve(strict=True)
    guard(old.parent==ROOT and patch(old.name)>=patch(VERSION),'Unexpected existing version')
    checkfiles(old)
    version,blobs=newer(json.loads(retrieve(INDEX,3500000)))
    guard(patch(version)>=patch(old.name),'Release index is older than installed version')
    if patch(version)>patch(old.name):
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='.in-') as src:
            d=Path(src)
            for filename,(expected,size) in blobs.items():
                data=retrieve(VENDOR+filename,size)
                guard(len(data)==size and hashlib.sha256(data).hexdigest()==expected,'Release metadata mismatch')
                (d/filename).write_bytes(data)
            install(d,version,blobs[name(version)][0])
    atomic_json(ROOT/'check.json',dict(version=version,ok=True,time=int(time.time())))
    print('Confirmed 1.4 LTS engine',version,flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--seed',type=Path)
    parser.add_argument('--check',action='store_true')
    a=parser.parse_args()
    if a.check:checkfiles(CURRENT.resolve(strict=True))
    else:
        guard(os.geteuid()==0,'Administrator required')
        ROOT.mkdir(mode=0o755,exist_ok=True)
        if a.seed:
            guard(not CURRENT.exists(),'Engine already installed')
            install(a.seed,VERSION,PIN,True)
        else:
            try:upgrade()
            except Exception:
                atomic_json(ROOT/'check.json',dict(time=int(time.time()),ok=False))
                raise
