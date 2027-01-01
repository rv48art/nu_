"""Private, synthetic archives only. No signing material, devices or ADB."""
import os,sys,hashlib,copy,json,zipfile,subprocess
from pathlib import Path
import volume_check as verify
def make(base,parts,broken=False):
    base.mkdir()
    f=base/'frames.zip'
    state={}
    with zipfile.ZipFile(f,'x',zipfile.ZIP_DEFLATED,compresslevel=2,allowZip64=True) as z:
        for i,k in enumerate(parts):
            item=zipfile.ZipInfo(k)
            item.compress_type=zipfile.ZIP_DEFLATED
            item.file_size=(65+i)*2**20
            buf=bytes([i+1])*2**20
            h=hashlib.sha256()
            with z.open(item,'w',force_zip64=i==2) as g:
                for _ in range(65+i):
                    g.write(buf);h.update(buf)
            state[Path(k).stem]=dict(bytes=(65+i)*2**20,sha256=h.hexdigest())
    digest=hashlib.sha256(f.read_bytes()).hexdigest()
    rows=['frames.zip\t%d\t%s'%(f.stat().st_size,digest)]
    for k in verify.names:
        row=state[Path(k).stem]
        rows.append('%s\t%d\t%s'%(k,row['bytes'],'0'*64 if broken and k=='product.img' else row['sha256']))
    (base/'partition-checks.tsv').write_text('\n'.join(rows)+'\n','ascii')
    return f,state,digest
def java(classes,f,positive):
    tool=Path(os.environ['JAVA_HOME'])/'bin/java.exe'
    p=subprocess.run([tool,'-Xmx150m','-XX:+UseSerialGC','-cp',classes,'PhoneArchive',f],stdin=subprocess.DEVNULL,timeout=140,
            capture_output=True,text=True,cwd=classes,creationflags=subprocess.CREATE_NO_WINDOW)
    if positive:verify.check(p.returncode==0 and 'No device was accessed' in p.stdout,'Java verification')
    else:verify.check(p.returncode!=0 and ('Digest mismatch' in p.stderr or 'Unexpected image.' in p.stderr),'Java rejection')
def main(label):
    import re
    check=verify.check
    check(__debug__ and re.fullmatch('zipread[1-9][0-9]?',label),'Lab label')
    base=Path(os.environ['NU_WORK'])/'proof'/label
    check(base.resolve()==base and base.drive=='D:' and not base.exists(),'New scratch area')
    base.mkdir()
    cmd=Path(os.environ['JAVA_HOME'])/'bin/javac.exe'
    source=Path(__file__).with_name('PhoneArchive.java').resolve()
    subprocess.run([cmd,'-encoding','UTF-8','-d',base,source],stdin=subprocess.DEVNULL,check=True,
                   timeout=140,creationflags=subprocess.CREATE_NO_WINDOW)
    f,r,h=make(base/'valid',verify.names)
    check(verify.inspect(f,r)==h,'Positive ZIP64 fixture')
    java(base,f,True)
    count=0
    def reject(f,r):
        nonlocal count
        try:verify.inspect(f,r)
        except (ValueError,zipfile.BadZipFile):count+=1
        else:raise ValueError('Bad partition accepted')
    for key in r:
        for field,val in [('sha256','0'*64),('bytes',r[key]['bytes']+4096),('bytes',r[key]['bytes']-1)]:
            v=copy.deepcopy(r)
            v[key][field]=val
            reject(f,v)
    for k in r:reject(f,{q:v for q,v in r.items() if q!=k})
    bad,s,_=make(base/'order',tuple(reversed(verify.names)))
    reject(bad,s)
    java(base,bad,False)
    alt,_,_=make(base/'badindex',verify.names,True)
    java(base,alt,False)
    check(count==13,'Expected 13 refusals')
    print('Python and Java both passed ZIP64,',count,'Python and two Java refusals')
if __name__=='__main__':main(*sys.argv[1:])
