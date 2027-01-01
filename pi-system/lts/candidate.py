"""Exercise the installed, unmodified verifier with a genuine signed vendor DEB.
Run only in the isolated offline Debian validation guest.
"""
from pathlib import Path
import sys,os,subprocess as sp,json,tempfile,shutil
lib=Path('/usr/lib/nu-os/guard-lts')
sys.path.insert(0,str(lib))
import refresh as r
def no(action,*args):
    try:action(*args)
    except (ValueError,TypeError,KeyError,OSError,sp.SubprocessError):return
    raise AssertionError('Expected refusal '+action.__name__)
arch=r.system()
assert os.geteuid()==0 and Path.cwd()==Path('/run/nu') and not Path('/run/systemd/system').exists()
assert not (r.state/r.token).exists()
folder,first=r.current()
assert folder==r.seed and first==r.initial(arch)
db='--database=/var/lib/clamav'
print('Scanner path',folder,flush=True)
for f in ('clamscan','sigtool'):
    local=r.call(folder,f,['--version']+([db] if f=='clamscan' else []),seconds=65)
    print(f,local.strip(),flush=True)
    assert '1.4.7' in local
    libs=sp.check_output(r.allowed_user()+['/usr/bin/env','LD_LIBRARY_PATH='+str(folder/'lib'),'/usr/bin/ldd',folder/'bin'/f],
                         timeout=90,stdin=sp.DEVNULL,env=r.env,cwd='/',text=True)
    assert 'not found' not in libs and str(folder/'lib/libclamav.so.12') in libs
version,selected=r.latest(json.loads(Path('feed.json').read_bytes()),arch)
assert version==first['version']
assert r.choose(True,True,True)=='Checked'
inputfile=Path.cwd()/'vendor'/r.name(arch,version)
assert selected[inputfile.name]==(inputfile.stat().st_size,first['package'])
sig=Path(str(inputfile)+'.sig')
assert selected[sig.name]==(sig.stat().st_size,r.sha(sig))
v=first['version']
pin=first['package']
no(r.verify,inputfile,arch,v,'0'*64)
no(r.verify,inputfile,'arm64' if arch=='amd64' else 'amd64',v,pin)
with tempfile.TemporaryDirectory(prefix='nu-check-',dir='/run/nu') as t:
    temp=Path(t)
    temp.chmod(0o755)
    trial=temp/inputfile.name
    shutil.copy(inputfile,trial)
    detached=Path(str(trial)+'.sig')
    detached.write_bytes(b'Not a signature\n')
    no(r.verify,trial,arch,v,pin)
    shutil.copy(sig,detached)
    print('NU-REJECTED-PIN-ARCH-SIGNATURE',flush=True)
    entry,engine=r.candidate(v,trial,arch,pin)
    assert entry==first and r.current()==(folder,first) and not (r.state/r.token).exists()
    print('NU-SIGNED-CANDIDATE-CLEAN',entry['manifest'],flush=True)
    # Check that a modified file in this throwaway directory would not pass.
    f=engine/'bin/sigtool'
    with f.open('ab') as out:out.write(b'\x01')
    no(r.checked,engine,entry)
    assert r.current()==(folder,first)
    print('NU-CANDIDATE-REFUSED-CHANGED-BYTES',flush=True)
# Exercise atomic state I/O with test files only and no installed-record changes.
with tempfile.TemporaryDirectory(prefix='nu-state-',dir='/run/nu') as t:
    real=r.state
    try:
        r.state=Path(t)
        r.save(r.state/r.token,first)
        assert r.receipt(r.state/r.token)==first
        r.save(r.state/'attempt.json',{'finished':False})
        assert r.receipt(r.state/'attempt.json')=={'finished':False}
        assert set(k.name for k in r.state.iterdir())=={r.token,'attempt.json'}
        no(r.save,r.state/'other',first)
    finally:r.state=real
assert not (r.state/r.token).exists() and r.current()==(folder,first)
print('NU-OFFLINE-UPDATER-PASS',flush=True)
