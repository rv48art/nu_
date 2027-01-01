# SPDX-License-Identifier: GPL-3.0-or-later
"""Use the verified, isolated Guard scanner. No system libraries are replaced."""
from capsule import *
import subprocess as sp,time
base=Path(__file__).resolve().parent
seed=base/'seed'
state=Path('/var/lib/nu-guard-lts')
database=Path('/var/lib/clamav')
token='current.json'
path='/usr/sbin:/usr/bin:/sbin:/bin'
env={'LC_ALL':'C.UTF-8','PATH':path,'HOME':'/'}
seed_ids={'arm64':'20e26160c63f2c7fbd7c29557a037ba1e8f5e521135070249064c2abda881a90',
          'amd64':'8e12a1e0dfed6cdca9cfa35632c3e790bde0e0a9cb86f2c4488a7d23c77b2861'}
def system():
    arch=architectures.get(os.uname().machine)
    need(arch in pins,'Unsupported processor')
    return arch
def trusted(f,folder=False):
    a=f.lstat()
    need(f.resolve()==f and (stat.S_ISDIR(a.st_mode) if folder else stat.S_ISREG(a.st_mode) and a.st_nlink==1) and
        not(a.st_uid or a.st_gid or a.st_mode & 0o022),'Incorrect scanner file owner or mode')
def receipt(f):
    trusted(f)
    need(0<f.stat().st_size<16384,'Invalid scanner record')
    return json.loads(f.read_bytes())
def valid(s):return type(s) is str and re.fullmatch('[a-f0-9]{64}',s)
def location(f,s):
    if s==version:return seed
    need(patch(s)>patch(version),'Unsupported engine version')
    return f/s
def select(registry,arch):
    need(set(registry)=={'version','checked','manifest','architecture','package'} and registry['architecture']==arch,'Wrong scanner record')
    s=registry['version']
    folder=location(state,s)
    need(valid(registry['manifest']) and valid(registry['package']) and
        type(registry['checked']) is int and registry['checked']>=0,'Incomplete engine record')
    if s==version:
        need(registry['manifest']==seed_ids[arch] and registry['package']==pins[arch],'Unexpected original engine')
    return folder
def checked(folder,entry):
    arch=entry['architecture']
    for d in (folder,folder/'bin',folder/'lib'):trusted(d,True)
    rec=folder/'engine.json'
    r=receipt(rec)
    need(sha(rec)==entry['manifest'] and r['package']==entry['package'] and r['version']==entry['version'] and
        r['architecture']==arch and set(r['contents'])==set(files),'Changed scanner manifest')
    need({f.name for f in folder.iterdir()}=={'bin','lib','engine.json'},'Unexpected scanner content')
    for section in ('bin','lib'):
        need({section+'/'+f.name for f in (folder/section).iterdir()}=={k for k in files if k.startswith(section+'/')},'Unexpected library')
    for k in files:
        f=folder/k
        trusted(f)
        need((k not in programs or os.access(f,os.X_OK)) and sha(f)==r['contents'][k],'Changed scanner file')
    return folder
def initial(arch):
    return dict(version=version,checked=0,architecture=arch,manifest=seed_ids[arch],package=pins[arch])
def current():
    arch=system()
    info=initial(arch)
    if os.path.lexists(state):
        trusted(state,True)
        if os.path.lexists(state/token):info=receipt(state/token)
    folder=select(info,arch)
    checked(folder,info)
    return folder,info
def environment(folder):return dict(env,LD_LIBRARY_PATH=str(folder/'lib'))
def allowed_user():
    if os.geteuid()==0:
        return ['/usr/bin/setpriv','--reuid=nobody','--regid=nogroup','--clear-groups','--no-new-privs']
    return []
def call(folder,cmd,args,seconds=25):
    need(cmd in ('clamscan','sigtool','libraries'),'Check request')
    if cmd=='libraries':
        argv=['/usr/bin/ldd',str(folder/'bin/clamscan')]
        setup=environment(folder)
    else:
        argv=[str(folder/'bin'/cmd),*args]
        setup=environment(folder)
    # Loader checks and tests run only as the caller or an unprivileged user.
    if os.geteuid()==0:
        argv=allowed_user()+['/usr/bin/env','LD_LIBRARY_PATH='+str(folder/'lib')]+argv
        setup=env
    return sp.check_output(argv,stdin=sp.DEVNULL,stderr=sp.STDOUT,env=setup,cwd='/',timeout=seconds,text=True,errors='replace')
def runtime(folder,info,strict=False):
    listing=call(folder,'libraries',[])
    for lib in libraries:
        need(any(row.split()[:3]==[Path(lib).name,'=>',str(folder/lib)] for row in listing.splitlines()),'Unexpected library resolution')
    need('not found' not in listing,'Missing runtime library')
    db='--database='+str(database)
    line=call(folder,'clamscan',['--version',db]).strip()
    need(line.startswith('ClamAV '+info['version']+'/') or (not strict and line=='ClamAV '+info['version']),'Scanner or signatures unavailable')
    if strict:
        out=call(folder,'clamscan',[db,'--official-db-only=yes','--no-summary','/etc/debian_version'],900)
        need('ERROR:' not in out,'Scanner could not load definitions')
    return line
def health():
    observe={'ok':False,'verified':False,'version':'Unavailable','checked':0}
    try:
        folder,info=current()
        line=runtime(folder,info)
        now=int(time.time())
        last=state/'attempt.json'
        done=False
        if os.path.lexists(last):
            recent=receipt(last)
            done=recent.get('finished') is True and type(recent.get('when')) is int and info['checked']<=recent['when']<=now
        observe.update(ok=True,verified=bool(done and info['checked'] and 0<=now-info['checked']<48*3600),
            version=info['version'],checked=info['checked'],detail=line)
    except (OSError,ValueError,TypeError,KeyError,sp.SubprocessError) as err:
        observe['detail']=type(err).__name__
    return observe
