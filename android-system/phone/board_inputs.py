"""Integrate signed ARM64 nu_ applications into a private Android product.
The board keeps its own kernel, trusted boot chain, vendor, radio and update policy.
This program operates on files only.
"""
from compose import *
from catalog import bt,java
import subprocess as sp
def run(*a):
    p=sp.run(a,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,encoding='utf8',errors='replace',timeout=2000,creationflags=sp.CREATE_NO_WINDOW)
    if p.returncode:raise ValueError(p.stdout[-420:])
    return p.stdout
from handset import phone,target
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED,ZIP_STORED
import textwrap,time
board=phone/'board'
def survey():
    names,all_names,originals=listing()
    board.mkdir(exist_ok=True)
    check(board.resolve()==board and board.drive=='D:','Board workspace')
    records=[]
    for i,k in enumerate(all_names[4:]):
        row=originals[k]
        f=row['path']
        check(f.resolve()==f and f.is_file() and f.name==row['apk'] and f.suffix=='.apk' and f.stat().st_size==row['bytes'],'APK '+k)
        check(re.fullmatch('[a-zA-Z0-9._]+',k) and re.fullmatch('[0-9a-f]{64}',row['sha256']) and re.fullmatch('[0-9a-f]{64}',row['sign']),'Identity')
        note=board/(k+'.json')
        if note.exists():
            m=read(note)
            check(all(m[n]==row[n] for n in ('id','sign','bytes','sha256')) and m['core']==(k in names),'Existing private receipt')
            records.append(m); continue
        r={a:row[a] for a in ('id','sign','bytes','sha256')}
        r.update(module='Nu_'+k.replace('.','_'),core=k in names)
        identity=run(bt/'aapt2.exe','dump','badging',f)
        check(("package: name='"+k+"'") in identity,'Android package '+k)
        r['versionCode']=int(re.search(r" versionCode='([0-9]+)'",identity).group(1))
        r['version']=re.search(r" versionName='([^'\n]*)'",identity).group(1)
        r['minSdk']=int(re.search(r"^(?:sdkVersion|minSdkVersion):'([0-9]+)'",identity,re.M).group(1))
        r['targetSdk']=int(re.search(r"^targetSdkVersion:'([0-9]+)'",identity,re.M).group(1))
        r['requiredLibraries']=re.findall("^uses-library:(?: name=)?'([^']+)'",identity,re.M)
        r['optionalLibraries']=re.findall("^uses-library-not-required:(?: name=)?'([^']+)'",identity,re.M)
        check(all(re.fullmatch('[A-Za-z0-9_.-]+',s) for s in r['requiredLibraries']+r['optionalLibraries']),'Library')
        check(boot.sha(f)==r['sha256'],'Input changed for '+k)
        fingerprint=run(java,'-Xmx250m','-jar',bt/'lib/apksigner.jar','verify','--print-certs',f)
        cert,=re.findall(r'Signer #1 certificate SHA-256 digest: ([0-9a-f]{64})',fingerprint)
        check(cert==r['sign'],'Changed signer '+k)
        try:
            run(bt/'zipalign.exe','-c','-p','4',f)
            r['aligned']=True
        except ValueError:
            r['aligned']=False
        jni={}
        with ZipFile(f) as z:
            r['compressedDex']=any(t.filename.endswith('.dex') and t.compress_type!=ZIP_STORED for t in z.infolist())
            r['compressedJni']=any(t.filename.startswith('lib/') and t.filename.endswith('.so') and t.compress_type!=ZIP_STORED for t in z.infolist())
            for t in z.infolist():
                if not t.filename.startswith('lib/arm64-v8a/') or not t.filename.endswith('.so'):continue
                name=Path(t.filename).name
                check(t.filename=='lib/arm64-v8a/'+name and re.fullmatch('lib[A-Za-z0-9._+-]+[.]so',name) and name not in jni and t.file_size<500*MiB,'Unexpected JNI member')
                with z.open(t) as data:
                    start=data.read(65536)
                    alignment=check_elf(start)
                    hx=hashlib.sha256(start)
                    while piece:=data.read(4*MiB):hx.update(piece)
                jni[name]=dict(bytes=t.file_size,alignment=alignment,sha256=hx.hexdigest())
            check(jni or not any(t.filename.startswith('lib/') and t.filename.endswith('.so') for t in z.infolist()),'Missing ARM64 '+k)
        r['native']=jni
        records.append(r)
        put(note,json.dumps(r,ensure_ascii=False,indent=2)+'\n')
        print('Checked',i+1,k,r['version'],r['bytes'],len(jni),str(r['aligned']),flush=True)
    num=len(records)
    check(num==33 and len(set(v['module'].lower() for v in records))==num and sum(q['core'] for q in records)==23,'Phone selection')
    print('Bundled ARM64 apps',len(records),'unaligned',[r['id'] for r in records if not r['aligned']],'native libraries',sum(len(r['native']) for r in records),flush=True)
    return records
if __name__=='__main__':survey()
