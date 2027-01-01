#!/usr/bin/python3 -ISB
# SPDX-License-Identifier: GPL-3.0-or-later
"""Accept only signed LTS builds after testing them as a low-privilege user."""
import sys,tempfile,time
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parent/'sdk')]
import nu_language as nu
from guard_lts import *
url='https://api.github.com/repos/Cisco-Talos/clamav/releases?per_page=24'
vendor='https://www.clamav.net/downloads/production/'
expiry=1804949514
fields='latest same identical signed complete tested'.split()
def choose(version_check,same,identical,signed=False,complete=False,tested=False):
    flags=(version_check,same,identical,signed,complete,tested)
    source=(here/'Select.nu').read_text('utf8')
    args=dict(zip(fields,map(int,flags)))
    a=nu.compile_text(source,args)
    need(a==nu.compile_text(nu.notation(source),args),'Update rule mismatch')
    answer,=nu.execute(a)
    return answer
def latest(releases,arch):
    need(type(releases) is list and 0<len(releases)<=24,'Unexpected release feed')
    found={}
    for entry in releases:
        if not isinstance(entry,dict) or entry.get('draft') is not False or entry.get('prerelease') is not False:continue
        matched=re.fullmatch(r'clamav-(1\.4\.[1-9][0-9]{0,3})',str(entry.get('tag_name','')))
        if not matched:continue
        v=matched[1]
        if patch(v)<patch(version):continue
        need(v not in found,'Duplicate LTS release')
        row=entry.get('assets')
        need(type(row) is list and 0<len(row)<=500,'Incomplete release')
        target=name(arch,v)
        pending={}
        for filename,limit in ((target,ceiling),(target+'.sig',16384)):
            choices=[t for t in row if isinstance(t,dict) and t.get('name')==filename]
            need(len(choices)==1,'Incomplete LTS release')
            meta=choices[0]
            text=meta.get('digest','')
            n=meta.get('size')
            need(type(text) is str and re.fullmatch('sha256:[a-f0-9]{64}',text)
                and type(n) is int and 0<n<=limit,'Unexpected release metadata')
            pending[filename]=(n,text[7:])
        if v==version:need(pending[target][1]==pins[arch],'Changed seed digest')
        found[v]=pending
    need(found,'No supported LTS release in the feed')
    v=max(found,key=patch)
    return v,found[v]
def receive(address,limit):
    # Downloads never run as root. No proxy credentials, personal configuration,
    # custom URLs or remote filenames are accepted as input.
    need(0<limit<=ceiling and (address==url or re.fullmatch(re.escape(vendor)+
        r'clamav-1\.4\.[1-9][0-9]{0,3}\.linux\.(?:aarch64|x86_64)\.deb(?:\.sig)?',address)),'Official sources only')
    argv=allowed_user()+['/usr/bin/curl','-q','--fail','--silent','--show-error','--proto','=https','--proto-redir','=https',
        '--max-redirs','4','--location','--connect-timeout','20','--max-time','360','--max-filesize',str(limit),
        '--user-agent','nu-Guard-LTS/0.3',address]
    for i in range(2):
        try:
            b=sp.check_output(argv,timeout=375,stdin=sp.DEVNULL,env=env,cwd='/')
            need(0<len(b)<=limit,'Download size')
            return b
        except sp.CalledProcessError as e:
            if i or e.returncode not in (5,6,7,16,18,28,52,55,56,92):raise
            time.sleep(4)
            argv.insert(-1,'--http1.1')
def verify(package,arch,v,pin):
    key=here/'cisco-talos.gpg'
    trusted(key)
    need(time.time()<expiry and sha(key)==keyhash,'Review the Talos signing key')
    sig=Path(str(package)+'.sig')
    for item in (package,sig):trusted(item)
    need(package.name==name(arch,v) and package.stat().st_size<=ceiling and sig.stat().st_size<=16384 and
        sha(package)==pin,'Wrong package or digest')
    # gpgv always receives this package's local public keyring.
    cmd=allowed_user()+['/usr/bin/gpgv','--keyring',str(key),'--status-fd','1',str(sig),str(package)]
    result=sp.run(cmd,env=env,stdin=sp.DEVNULL,capture_output=True,timeout=150,cwd='/')
    good=[s.split() for s in result.stdout.decode('utf8','replace').splitlines() if s.startswith('[GNUPG:] VALIDSIG ')]
    need(result.returncode==0 and len(good)==1 and good[0][2]==signer and good[0][-1]==signer and
        not any(b in result.stdout for b in (b'EXPKEYSIG',b'REVKEYSIG',b'EXPSIG',b'BADSIG',b'ERRSIG')),'Talos signature failed')
    text=sp.check_output(allowed_user()+['/usr/bin/dpkg-deb','-f',str(package),'Package','Version','Architecture'],
           env=env,timeout=90,stdin=sp.DEVNULL,cwd='/',text=True)
    metadata=dict(line.split(': ',1) for line in text.splitlines())
    need(metadata['Package']=='clamav' and metadata['Architecture']==arch and
        re.fullmatch(re.escape(v)+r'-[0-9]+',metadata['Version']),'Unexpected signed package metadata')
def sync(d):
    fd=os.open(d,os.O_DIRECTORY|os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def save(file,entry):
    need(file.parent==state and file.name in {token,'attempt.json'},'Local result only')
    with tempfile.NamedTemporaryFile(mode='w',prefix='.new-',dir=state,delete=False) as t:
        json.dump(entry,t,sort_keys=True)
        t.write('\n')
        t.flush();os.fchmod(t.fileno(),0o644);os.fsync(t.fileno())
    try:os.replace(t.name,file);sync(state)
    finally:Path(t.name).unlink(missing_ok=True)
def candidate(v,package,arch,pin):
    verify(package,arch,v,pin)
    work=package.parent/'engine'
    work.mkdir(mode=0o755)
    work.chmod(0o755)
    extract(package,work,arch,v,pin)
    entry=dict(architecture=arch,version=v,package=pin,manifest=sha(work/'engine.json'),checked=0)
    checked(work,entry)
    runtime(work,entry,strict=True)
    return entry,work
def update():
    previous,original=current()
    arch=original['architecture']
    old=original['version']
    need(1700000000<time.time()<expiry,'Check the clock and update the Talos public key before its expiry')
    v,assets=latest(json.loads(receive(url,10000000)),arch)
    package=name(arch,v)
    pin=assets[package][1]
    result=choose(patch(v)>=patch(old),v==old,pin==original['package'])
    if result=='Checked':
        runtime(previous,original)
        entry=dict(original)
    else:
        need(result=='Verify' and patch(v)>patch(old),'Release index changed or became older')
        need(shutil.disk_usage(state).free>512*1024**2,'Free at least 512 MiB for an engine update')
        with tempfile.TemporaryDirectory(dir=state,prefix='.verify-') as name0:
            work=Path(name0)
            work.chmod(0o755)
            for item,(n,digest) in assets.items():
                target=work/item
                b=receive(vendor+item,n)
                need(len(b)==n and hashlib.sha256(b).hexdigest()==digest,'Unexpected release bytes')
                with target.open('xb') as f:f.write(b)
                del b
                target.chmod(0o644)
            entry,folder=candidate(v,work/package,arch,pin)
            need(choose(True,False,False,True,True,True)=='Activate','Activation policy')
            dest=select(entry,arch)
            need(dest.parent==state and previous!=dest,'New version directory')
            if not os.path.lexists(dest):
                sync(folder/'bin');sync(folder/'lib');sync(folder)
                folder.rename(dest)
                sync(state)
            checked(dest,entry)
            runtime(dest,entry)
    # The only selection change is the final atomic record replacement.
    need(current()[1]==original,'Concurrent update detected')
    entry['checked']=int(time.time())
    save(state/token,entry)
    print('Guard verified ClamAV',entry['version'],'for',arch)
def main():
    import fcntl
    need(sys.argv[1:]==['--refresh'] and here==Path('/usr/lib/nu-os/guard-lts') and os.geteuid()==0,'Installed updater only')
    os.chdir('/')
    os.umask(0o022)
    state.mkdir(mode=0o755,exist_ok=True)
    trusted(state,True)
    with (state/'.lock').open('a') as lock:
        trusted(state/'.lock')
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        save(state/'attempt.json',dict(when=int(time.time()),finished=False))
        update()
        save(state/'attempt.json',dict(when=int(time.time()),finished=True))
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,TypeError,KeyError,sp.SubprocessError,tarfile.TarError,struct.error) as error:
        print('Guard could not finish its engine check.',str(error)[:160],file=sys.stderr)
        sys.exit(2)
