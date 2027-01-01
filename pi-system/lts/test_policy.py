"""Offline release selector, capsule and dashboard checks for nu_ Guard."""
import sys,json,itertools,copy
from pathlib import Path
src=Path(__file__).resolve().parent
sys.path[:0]=[str(src),str(src.parent.parent/'sdk')]
import refresh as r
def require(valid,key):
    if not valid:raise RuntimeError('Test failed: '+key)
def policy():
    for flags in itertools.product((0,1),repeat=6):
        latest,same,identical,signed,complete,tested=flags
        want='Review'
        if latest:
            if same:want='Checked' if identical else 'Review'
            elif not signed:want='Verify'
            elif complete and tested:want='Activate'
        require(r.choose(*flags)==want,'release selector')
    fields='engine definitions recent refresh updater verified updates'.split()
    reasons=['Check the signed Guard engine','Download the virus definitions','Refresh the virus definitions',
        'Check automatic signature updates','Check the Guard engine timer','Check for a newer Guard engine',
        'Review Debian security updates','On-demand scans ready']
    code=(src/'GuardStatus.nu').read_text('utf8')
    glyphs=r.nu.notation(code)
    for flags in itertools.product((0,1),repeat=7):
        a,b=[r.nu.compile_text(text,dict(zip(fields,flags))) for text in (code,glyphs)]
        require(a==b and list(r.nu.execute(a))==[reasons[(flags+(0,)).index(0)]],'dashboard')
    print('Verified both notations for 64 activation and 128 dashboard decisions')
def cases(feed):
    rejected=0
    def deny(fn,*args):
        nonlocal rejected
        try:fn(*args)
        except (ValueError,TypeError,KeyError):rejected+=1;return
        raise RuntimeError('Accepted malformed '+fn.__name__)
    for v in ('1.5.0','1.4.0','1.4.09','1.4.-8','1.4.10000','1.4.7/deb','1.4.7\n',None,[]) :deny(r.patch,v)
    for address in ('','file:///','https://invalid.invalid/',' '+r.url,r.vendor+'clamav-1.4.7.linux.x86_64.deb/'):
        deny(r.receive,address,15)
    for arch in sorted(r.pins):
        v,group=r.latest(feed,arch)
        require(v==r.version and group[r.name(arch,v)][1]==r.pins[arch],'official release metadata')
        seed=r.initial(arch)
        require(r.select(seed,arch)==r.seed,'embedded package')
        for change in (dict(version='1.4.6'),dict(other=0),dict(checked=-1),dict(checked=True),dict(architecture='other'),
                       dict(manifest='a'*64),dict(package='b'*64),dict(version='../other')):deny(r.select,dict(seed,**change),arch)
        item=next(i for i in feed if i['tag_name']=='clamav-'+v)
        key=r.name(arch,v)
        pair=[s for s in item['assets'] if s['name'] in (key,key+'.sig')]
        for bad in (None,[],[item]*25,[item,item],[dict(item,draft=True)],[dict(item,prerelease=True)],
                    [dict(item,assets=pair[:1])],[dict(item,assets=pair*2)],[dict(item,assets=False)]):deny(r.latest,bad,arch)
        for k in range(2):
            for change in (dict(size=-1),dict(size=0),dict(size=True),dict(size=r.ceiling+1),dict(digest='bad'),dict(name='../file')):
                bad=copy.deepcopy(pair);bad[k].update(change)
                deny(r.latest,[dict(item,assets=bad)],arch)
        altered=[dict(t,digest='sha256:'+'1'*64) if t['name']==key else t for t in pair]
        deny(r.latest,[dict(item,assets=altered)],arch)
        # Numerical ordering when the next patch has more than one digit.
        versions=[dict(item,tag_name='clamav-1.4.'+n,assets=[dict(t,name=t['name'].replace(v,'1.4.'+n)) for t in pair]) for n in ('11','9','10')]
        require(r.latest([item]+versions,arch)[0]=='1.4.11','numeric order')
        print('ClamAV',arch,v,group[key][0])
    print('Rejected',rejected,'malformed inputs')
if __name__=='__main__':
    policy()
    cases(json.loads(Path(sys.argv[1]).read_bytes()))
