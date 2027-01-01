"""Download Debian packages against the archive's signed release indexes."""
from host import *
import urllib.request,datetime,time,lzma,gzip,io
inp=w/'inputs'
base='https://deb.debian.org/debian/'
keys=['deb12.gpg','debkey.gpg','releasekey.gpg']
allowed={'B8B80B5B623EAB6AD8775C45B7C5D7D6350947F8','04B54C3CDCA79751B16BC6B5225629DF75B188BD','41587F7DB8C774BCCF131416762F67A0B2C39DE4'}
def fetch(url,dest,digest=None,size=None):
    if not url.startswith('https://') or dest.resolve()!=dest:raise ValueError('Check locations')
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():
        temp=dest.parent/(dest.name+'.download')
        for attempt in range(5):
            try:
                with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'nu OS private build / Debian 13'}),timeout=120) as a:
                    if a.status!=200 or not a.url.startswith('https://'):raise ValueError('Require HTTPS')
                    if temp.exists() and (temp.is_symlink() or temp.resolve()!=temp or temp.stat().st_nlink!=1):raise ValueError('Unexpected intermediate')
                    with temp.open('wb') as f:
                        while b:=a.read(1024**2):
                            if f.tell()+len(b)>(size or 32*1024**2):raise ValueError('Size limit')
                            f.write(b)
                if (size and temp.stat().st_size!=int(size)) or (digest and sha(temp)!=digest):raise ValueError('Digest mismatch '+dest.name)
                temp.rename(dest);break
            except OSError as err:
                if attempt==4:raise
                print('Retry',dest.name,str(err)[:112],flush=True);time.sleep(2**attempt)
    if (size and dest.stat().st_size!=int(size)) or (digest and sha(dest)!=digest):raise ValueError('Package mismatch '+dest.name)
    return dest
def verify_release(file,keys,allowed):
    assert sha(gpg)=='fa18faa5d476139ef4c7c87308d25cc9c16bf72bae4181e11e5d527258a32b26'
    home=w/'gph';home.mkdir(exist_ok=True)
    command=[gpg,'--homedir',home,'--status-fd','1']
    for k in keys:command.extend(['--keyring',k])
    proc=sp.run([*command,file],capture_output=True,encoding='utf8',errors='replace',timeout=60,creationflags=sp.CREATE_NO_WINDOW)
    valid=[r for r in proc.stdout.splitlines() if r.startswith('[GNUPG:] VALIDSIG ')]
    if proc.returncode or not valid or not all(r.split()[-1] in allowed for r in valid):raise ValueError('Debian verification '+proc.stderr[-510:])
    print('Valid release',file.name,'signers',len(valid),flush=True)
def index(arch):
    assert arch in ('amd64','arm64')
    release=fetch(base+'dists/trixie/InRelease',inp/'trixie.Release')
    kr=prev/'build-inputs/downloads'
    verify_release(release,[kr/k for k in keys],allowed)
    data=release.read_text('utf8')
    assert '\nCodename: trixie\n' in data and '\nVersion: 13.' in data
    path='main/binary-'+arch+'/Packages.xz'
    digest,length=re.findall(r'^ ([a-f0-9]{64})\s+(\d+) '+re.escape(path)+'$',data,re.M)[0]
    f=fetch(base+'dists/trixie/'+path,inp/('trixie-'+arch+'.xz'),digest,int(length))
    print('Verified',f.name,f.stat().st_size,digest[:12])
    return f
def paragraphs(reader):
    fields={};save=None
    for row in reader:
        l=row.rstrip()
        if not l:
            if fields:yield fields
            fields={};save=None
        elif l.startswith(' '):
            if save:fields[save]+=' '+l.strip()
        else:
            key,_,val=l.partition(':')
            if key in {'Package','Version','Architecture','SHA256','Size','Installed-Size','Filename','Depends','Pre-Depends','Provides','Multi-Arch','Conflicts','Breaks','Replaces','Status','Source','Essential'}:
                fields[key]=val.strip();save=key
            else:save=None
    if fields:yield fields
def load_index(file):
    with lzma.open(file,'rt',encoding='utf8',errors='replace') as f:
        return {r['Package']:r for r in paragraphs(f)}
def package(r,folder=inp/'pool'):
    name=r['Filename']
    if not re.fullmatch(r'pool/(?:main|non-free-firmware)/[A-Za-z0-9_.+\-/~]+\.deb',name) or '..' in name:raise ValueError(name)
    return fetch(base+name,folder/Path(name).name,r['SHA256'],int(r['Size']))
def main():
    for arch in ['arm64','amd64']:
        idx=load_index(index(arch))
        key='linux-image-cloud-'+arch
        meta=idx[key]
        print(arch,len(idx),meta['Depends'],flush=True)
        for k in [meta['Depends'].split()[0],'busybox-static']:
            f=package(idx[k]);print('Verified',f.name,f.stat().st_size,flush=True)
        del idx
if __name__=='__main__':main()
