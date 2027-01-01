"""Assemble an offline, signed Debian package set. Validate the final plan with APT in the guest."""
from catalogs import *
from functools import cmp_to_key
import collections
def nonnumeric(c):return -1 if c=='~' else 0 if not c or c.isdigit() else ord(c) if c.isalpha() else ord(c)+256
def component(a,b):
    while a or b:
        while a and not a[0].isdigit() or b and not b[0].isdigit():
            va,vb=nonnumeric(a[:1]),nonnumeric(b[:1])
            if va!=vb:return va-vb
            a=a[1:];b=b[1:]
        x=re.match(r'\d*',a)[0];y=re.match(r'\d*',b)[0]
        if int(x or 0)!=int(y or 0):return int(x or 0)-int(y or 0)
        a=a[len(x):];b=b[len(y):]
    return 0
def cmpver(a,b):
    def split(v):
        epoch,_,body=v.partition(':')
        if not _:epoch,body='0',epoch
        version,sep,rev=body.rpartition('-')
        if not sep:version,rev=rev,'0'
        return int(epoch),version,rev
    ae,av,ar=split(a);be,bv,br=split(b)
    return (ae-be) or component(av,bv) or component(ar,br)
def atom(x):
    m=re.fullmatch(r'([a-z0-9+.-]+)(?::[a-z0-9-]+)?(?:\s*\((>=|=|<=|<<|>>)\s*([^) ]+)\))?',x.strip())
    if not m:raise ValueError('Dependency '+x[:136])
    return m.groups()
def ok(version,req):
    k,op,needed=req
    if not op:return True
    if not version:return False
    r=cmpver(version,needed)
    return {'=':r==0,'>=':r>=0,'<=':r<=0,'<<':r<0,'>>':r>0}[op]
def rules(row):
    for group in ('Pre-Depends','Depends'):
        for part in row.get(group,'').split(','):
            if part.strip():yield [atom(a) for a in part.split('|')]
def provides(row):
    for part in row.get('Provides','').split(','):
        if part.strip():
            k,_,v=atom(part)
            yield k,v
def versions(a,b):
    return cmpver(a['Version'],b['Version']) or (int(a['_repo']=='pi')-int(b['_repo']=='pi'))
def resolve(arch,basePkgs,targets,ban=()):
    found=collections.defaultdict(list);providers=collections.defaultdict(list)
    for row in getsets(arch):
        k=row['Package']
        if k in ban or row['Architecture'] not in (arch,'all'):continue
        found[k].append(row)
        for t,v in provides(row):providers[t].append((k,v,row))
    installed=basePkgs.copy()
    chosen={}
    aliases=collections.defaultdict(list)
    def expose(row):
        for k,v in provides(row):aliases[k].append((row['Package'],v,row['Version']))
    for r in installed.values():expose(r)
    def covered(req):
        k=req[0]
        if k in installed and ok(installed[k]['Version'],req):return True
        return any(installed[real]['Version']==basev and ok(v,req) for real,v,basev in aliases.get(k,[]))
    def choose(opts):
        for req in opts:
            k=req[0];table=[r for r in found.get(k,[]) if ok(r['Version'],req)]
            if table:return max(table,key=cmp_to_key(versions))
        for req in opts:
            for k,v,r in providers[req[0]]:
                if ok(v,req):return max([row for real,h,row in providers[req[0]] if real==k and ok(h,req)],key=cmp_to_key(versions))
        return None
    pending=collections.deque([('requested',[atom(k)]) for k in targets])
    while pending:
        source,alts=pending.popleft()
        if any(covered(req) for req in alts):continue
        s=choose(alts)
        if not s:raise ValueError('Unresolved '+source+' needs '+str(alts))
        name=s['Package'];old=installed.get(name,{}).get('Version')
        if old and cmpver(old,s['Version'])>0:raise ValueError('No downgrades '+name+' from '+old+' to '+s['Version']+' for '+source)
        if old:print('Replace',name,old,'with',s['Version'],'for',source)
        installed[name]=s;chosen[name]=s;expose(s)
        pending.extend((name,parts) for parts in rules(s))
    for k,s in chosen.items():
        for alts in rules(s):
            if not any(covered(req) for req in alts):raise ValueError('Review '+k+' '+str(alts))
    return chosen
def pi_installed(name='pi'):
    with (inp/(name+'.status')).open('rt',encoding='utf8',errors='replace') as f:
        return {r['Package']:r for r in paragraphs(f) if r['Status'].endswith(' installed')}
core='''python3 python3-pyside6.qtwidgets python3-pyside6.qtsvg python3-pyside6.qtmultimedia
 python3-pyside6.qtmultimediawidgets python3-pyside6.qttexttospeech python3-pil python3-cryptography
 python3-gi python3-numpy python3-qrcode python3-opencv python3-psutil ffmpeg poppler-utils
 shared-mime-info fontconfig libstdc++6 libseccomp2 bubblewrap util-linux gir1.2-nm-1.0 network-manager
 wireguard-tools qt6-speech-speechd-plugin xdg-utils dbus-x11 libssl3t64 zlib1g'''.split()
build='gcc libssl-dev zlib1g-dev libc6-dev binutils xvfb xauth x11-utils'.split()
pi_apps='firefox vlc galculator lxterminal mousepad nm-connection-editor clamav clamav-freshclam unattended-upgrades imagemagick qt6-wayland'.split()
def main():
    arch,variant=sys.argv[1:3]
    if variant=='pi':targets=core+build+pi_apps;orig=pi_installed()
    elif variant=='pc':
        targets=core+build+'clamav clamav-freshclam attr erofs-utils python3-apt firefox-esr xdg-utils qt6-wayland'.split()
        orig=pi_installed('pc')
    elif variant=='installer':
        targets='''unattended-upgrades vlc vlc-bin vlc-data vlc-l10n
            vlc-plugin-access-extra vlc-plugin-base vlc-plugin-notify vlc-plugin-qt
            vlc-plugin-samba vlc-plugin-skins2 vlc-plugin-video-output
            vlc-plugin-video-splitter vlc-plugin-visualization libproxy-tools libmtp-runtime'''.split()
        orig=pi_installed('pc')
        orig.update(json.loads((inp/'pc-amd64-packages.json').read_bytes()))
    elif variant=='phone':
        targets='attr erofs-utils file'.split();orig=pi_installed('pc')
    elif variant=='handset':
        targets='make gcc gcc-aarch64-linux-gnu libc6-dev libc6-dev-arm64-cross libssl-dev libelf-dev flex bison device-tree-compiler file bc perl gawk cpio kmod xz-utils zstd pkg-config clang-19 lld-19 llvm-19'.split()
        orig=pi_installed('pc')
    elif variant=='workers':
        targets='make gcc g++ g++-aarch64-linux-gnu gcc-aarch64-linux-gnu libc6-dev libc6-dev-arm64-cross cmake file'.split();orig=pi_installed('pc')
    elif variant=='test':targets=core+build+'bash dash coreutils dpkg apt ca-certificates xz-utils findutils grep gawk sed passwd tar gzip file diffutils base-files base-passwd mawk perl-base bzip2 mount zstd libcap2-bin erofs-utils attr e2fsprogs gdisk libzstd1 clamav clamav-freshclam openssl qt6-wayland'.split();orig={}
    elif variant=='tools':targets=build[:-3]+['libc6','dash','coreutils','bash','make','diffutils','findutils','grep','gawk','sed','tar','gzip','mawk','perl-base','python3','python3-minimal','file','base-files','dpkg','xz-utils','bzip2','dpkg-dev'];orig={}
    else:raise ValueError(variant)
    selected=resolve(arch,orig,targets,ban=['exim4','exim4-daemon-light','exim4-daemon-heavy'])
    print(arch,variant,'packages',len(selected),'download bytes',sum(int(r['Size']) for r in selected.values()),'on disk KiB',sum(int(r.get('Installed-Size','0')) for r in selected.values()),flush=True)
    name=variant+'-'+arch
    (inp/(name+'-packages.json')).write_text(json.dumps(selected,indent=2,sort_keys=True)+'\n','utf8')
    if 'download' not in sys.argv:return
    import concurrent.futures
    def job(r):
        f=obtain(r)
        return (f.name,f.stat().st_size)
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        for i,(k,n) in enumerate(ex.map(job,selected.values())):
            print(i+1,k,n,flush=True)
    print('Verified',name,len(selected),'Debian packages',flush=True)
if __name__=='__main__':main()
