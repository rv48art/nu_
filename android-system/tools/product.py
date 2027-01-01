"""Compose an Android 17 emulator product. The APKs stay signed, unprivileged and unaltered."""
from pathlib import Path
import json,re,zipfile,sys,os,subprocess,stat,hashlib,shutil,time
from layout import check,build,MiB,align,readat
import boot
from boot import sha
src=Path(__file__).resolve().parents[1]
w=Path(os.environ['NU_WORK'])
sys.path.insert(0,str(Path(os.environ.get('NU_LANG',src.parent/'sdk'))))
import nu_language
tools=w/'linux-tools/bin'
os.environ['PATH']=str(tools)+';'+os.environ['PATH']
from asset_paths import x86
ref=w/'reference/x86_64'
parts=w/'parts'
baseapps=Path(os.environ['NU_LAB'])/'apps'
def say(*s):print(*s,flush=True)
def put(f,b):
    if isinstance(b,str):b=b.encode('utf8')
    f.parent.mkdir(parents=True,exist_ok=True)
    if f.exists():
        check(f.read_bytes()==b,'Changed build input '+f.name)
    else:
        with f.open('xb') as g:g.write(b)
def cmdline_path(f):
    check(f.is_file() and f.resolve()==f and (f.drive in ('D:','E:') or f.is_relative_to(Path(os.environ['NU_TEMP_DISK']))) and '"' not in str(f) and '\n' not in str(f),'Input outside build area')
    return '"/cygdrive/'+f.drive[0].lower()+f.as_posix()[2:]+'"'
def run(verb,args,stage,log=None,expected=(0,)):
    exe=tools/(verb+'.exe')
    p=subprocess.run([exe,*map(str,args)],cwd=stage,encoding='utf8',errors='replace',stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=18000,creationflags=subprocess.CREATE_NO_WINDOW)
    if log:(stage/log).write_bytes(p.stdout.encode())
    if p.returncode not in expected:raise RuntimeError('Tool '+verb+' failed '+str(p.returncode)+'\n'+p.stdout[-800:])
    return p.stdout
def profile(full,overrides,selected=None):
    names=nu_language.execute(nu_language.compile_text((src/'Product.nu').read_text('utf8'),{'full':int(full)}))
    identity,brand,label,activity=names[:4]
    check([identity,brand,label,activity]==['nu_avd_x86_64','nu_','nu_ OS','art.nu.home/.Home'],'Unexpected OS identity')
    if selected is not None:
        # Keep the canonical product order. Reject foreign and duplicate IDs.
        approved=[k for k in names[4:] if k in selected]
        check(full and approved==list(selected) and len(approved)==len(set(approved)) and activity.partition('/')[0] in approved,'Approved APK selection')
        names=names[:4]+approved
    manifest=baseapps/'packages.json'
    check(sha(manifest)=='c1b4ec0eb8bd0f69f7269b0320a79904e5bae4005f539303d3ed799450964110','Android input manifest changed')
    packages={d['id']:{**d,'path':baseapps/d['apk']} for d in json.loads(manifest.read_bytes())}
    if overrides:
        for record in json.loads(Path(overrides).read_bytes()):
            key=record['id']
            if key not in names[4:]:raise ValueError(key)
            packages[key]=dict(record,path=Path(record['path']))
    items=[]
    for key in names[4:]:
        item=packages[key]
        p=item['path']
        check(p.resolve()==p and p.suffix=='.apk' and sha(p)==item['sha256'] and p.stat().st_size==item['bytes'],'APK verification '+key)
        for i,s in enumerate(item.get('splits',()),1):
            f=Path(s['path'])
            check(s['id']==key and s['sign']==item['sign'] and s['apk']==f.name=='config.harures'+str(i)+'.apk','APK split identity '+key)
            check(f.parent==p.parent and f.resolve()==f and f.stat().st_size==s['bytes'] and sha(f)==s['sha256'],'APK split hash '+key)
            with zipfile.ZipFile(f) as z:
                check('AndroidManifest.xml' in z.namelist() and all(name in ('AndroidManifest.xml','resources.arsc') or name.startswith(('assets/','META-INF/')) for name in z.namelist()),'Non-asset split '+key)
        appdir='Nu_'+key.replace('.','_')
        files={}
        with zipfile.ZipFile(p) as arc:
            arches={x.filename.split('/')[1] for x in arc.infolist() if x.filename.startswith('lib/') and x.filename.endswith('.so')}
            check(not arches or 'x86_64' in arches,'Missing x86-64 '+key)
            for x in arc.infolist():
                if x.filename.startswith('lib/x86_64/') and x.filename.endswith('.so') :
                    check(re.fullmatch(r'lib/x86_64/lib[A-Za-z0-9._+\-]+\.so',x.filename) and x.file_size<500*MiB,'Unexpected JNI member')
                    files[x.filename]=x.file_size
        items.append({**item,'directory':appdir,'native_libraries':files})
        say('APK',key,item['bytes'],len(files))
    check(len(set(i['id'] for i in items))==len(items),'Duplicate identity')
    return (identity,brand,label,activity),items
def config(stage,identity,seq,items,extras=()):
    pn,brand,model,home=identity
    fp=f'{brand}/{pn}/emu64x:17/CE4A.260930.018/{seq}:userdebug/test-keys'
    raw=parts/'stock.prop'
    check(sha(raw)=='decc2326148baebc6580bad12ff0124b0a043ad02d8b40279a57e59c36f729c6','Wrong base property file')
    show=f'{model} · Android 17 · {seq}'
    vals={'ro.com.android.dataroaming':'false','ro.product.product.name':pn,'ro.product.product.brand':brand,'ro.product.product.model':model,'ro.product.product.manufacturer':'Haru Studio',
          'ro.product.build.fingerprint':fp,'ro.build.display.id':show,'ro.build.flavor':pn+'-userdebug',
          'ro.product.build.version.incremental':seq,'ro.build.version.incremental':seq,'ro.build.description':f'{pn}-userdebug 17 CE4A.260930.018 {seq} test-keys'}
    lines=raw.read_text('utf8').splitlines()
    for k,v in vals.items():
        ix,=[i for i,l in enumerate(lines) if l.startswith(k+'=')]
        lines[ix]=k+'='+v
    put(stage/'build.prop','\n'.join(lines)+'\n')
    put(stage/'home.xml',f'''<?xml version="1.0" encoding="utf-8"?>
<preferred-activities>
  <item name="{home}" always="true">
    <filter>
      <action name="android.intent.action.MAIN"/>
      <cat name="android.intent.category.HOME"/>
      <cat name="android.intent.category.DEFAULT"/>
    </filter>
  </item>
</preferred-activities>
''')
    put(stage/'label.bin',b'u:object_r:system_file:s0\0')
    catalogue=[{k:v for k,v in d.items() if k not in ('path','native_libraries','splits')} for d in items]
    for cat,d in zip(catalogue,items):
        if d.get('splits'):cat['splits']=[{k:v for k,v in s.items() if k!='path'} for s in d['splits']]
    data=dict(id=pn,model=model,version=seq,home=home,source='Android 17 / API 37.2 / CE4A.260930.018 / 17096306',fingerprint=fp,packages=catalogue)
    put(stage/'nu-product.json',json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    return data
def write_ops(stage,items,extra=()):
    commands=[];objects={};dirs=set()
    def meta(dest,mode):
        check(re.fullmatch('/[a-zA-Z0-9_+./-]+',dest) and '..' not in dest,'Invalid relative path')
        for field,value in [('mode',mode),('uid',0),('gid',0)]:
            commands.append(f'set_inode_field {dest} {field} {value}')
        commands.append(f'ea_set -f label.bin {dest} security.selinux')
    def folder(dest):
        if dest in dirs:return
        commands.append('mkdir '+dest);meta(dest,'040755');dirs.add(dest)
    def file(f,dest,mode='0100644'):
        check(dest not in objects,'Duplicate path '+dest)
        parent,name=dest.rsplit('/',1)
        commands.extend([f'cd {parent}',f'write {cmdline_path(f)} {name}','cd /'])
        meta(dest,mode)
        objects[dest]={'size':f.stat().st_size,'sha256':sha(f),'mode':mode}
    commands.append('rm /etc/build.prop')
    file(stage/'build.prop','/etc/build.prop','0100600')
    folder('/etc/preferred-apps')
    file(stage/'home.xml','/etc/preferred-apps/nu-home.xml')
    file(stage/'nu-product.json','/etc/nu-product.json')
    file(parts/'boot-tall.zip','/media/bootanimation.zip')
    for item in items:
        d='/app/'+item['directory']
        folder(d)
        file(item['path'],d+'/'+item['directory']+'.apk')
        for s in item.get('splits',()):file(Path(s['path']),d+'/'+s['apk'])
        if item['native_libraries']:
            folder(d+'/lib');folder(d+'/lib/x86_64')
            with zipfile.ZipFile(item['path']) as z:
                for name in item['native_libraries']:
                    p=stage/'jni'/item['directory']/Path(name).name
                    p.parent.mkdir(parents=True,exist_ok=True)
                    if not p.exists():
                        with z.open(name) as a,p.open('xb') as b:shutil.copyfileobj(a,b,1048576)
                    else:
                        with z.open(name) as r:check(hashlib.file_digest(r,'sha256').hexdigest()==sha(p),'JNI checksum')
                    execfile=item['id']=='art.nu.guard' or (item['id']=='com.wireguard.android' and p.name in ('libwg-quick.so','libwg.so'))
                    file(p,d+'/'+name,'0100755' if execfile else '0100644')
    for dst,f in extra:file(f,dst)
    put(stage/'write.txt','\n'.join(commands)+'\n')
    put(stage/'objects.json',json.dumps(objects,indent=2)+'\n')
    put(stage/'inspect.txt',''.join(f'stat {s}\n' for s in [*objects,*sorted(dirs)]))
    return objects,dirs
def validate(stage,objects,dirs):
    raw=run('debugfs',['-f','inspect.txt','product.img'],stage,'inspection.txt')
    stats=re.split('debugfs: +stat ',raw)[1:]
    check(len(stats)==len(objects)+len(dirs),'Missing files')
    for s in stats:
        path,body=s.split('\n',1)
        if path in objects:
            size=objects[path]['size'];mode=objects[path]['mode'][-4:]
            check('Size: '+str(size)+'\n' in body and 'Mode:  '+mode in body,'Check size or mode '+path+' '+body[:280])
        else:check(path in dirs and 'Mode:  0755' in body,'Check directory '+path)
        check('security.selinux (26) = "u:object_r:system_file:s0\\000"' in body and re.search(r'User:\s+0\s+Group:\s+0',body),'Check SELinux/owner '+path)
    say('PASS permissions and SELinux labels',len(stats))
def prepare(stage,items,blank=None,reference_product=None):
    if not stage.is_dir():raise ValueError('Missing stage')
    target=stage/'product.img'
    objects,dirs=write_ops(stage,items)
    payload=sum(align(o['size'],4096) for o in objects.values())
    size=align(440270848+payload+max(120*MiB,payload//70),16*MiB)
    say('Preparing',size,'bytes')
    if blank:
        check(not target.exists() and blank.parent==parts and blank.name=='blank.img' and blank.drive==stage.drive,'Check new build location')
        blank.rename(target)
    else:
        seed=reference_product if reference_product is not None else (parts/'product.img')
        if reference_product is not None:
            check(seed.resolve()==seed and seed.parent==stage and seed.name=='stock-product.img' and
                  seed.stat().st_size==447414272 and sha(seed)=='c4dda3a561695090fa895e11ca3ab12cf3eba97c263c7a6e590f68867e732882','Android 17 stock product for this build')
        with seed.open('rb') as f,target.open('xb') as g:
            n=440270848
            while n:
                b=f.read(min(4*MiB,n));check(b,'Truncated base')
                g.write(b);n-=len(b)
        run('e2fsck',['-fy','-E','unshare_blocks','product.img'],stage,'expand.txt',(0,1))
    run('e2fsck',['-fn','product.img'],stage,'check-base.txt')
    run('resize2fs',['product.img',size//4096],stage,'resize.txt')
    run('e2fsck',['-fn','product.img'],stage,'check-grown.txt')
    result=run('debugfs',['-w','-f','write.txt','product.img'],stage,'written.txt')
    issues=[r for r in result.splitlines() if r.strip() and not r.startswith(('debugfs:','debugfs 1.','Allocated inode:'))]
    if issues:raise ValueError(issues[:7])
    run('e2fsck',['-fn','product.img'],stage,'check-final.txt')
    validate(stage,objects,dirs)
    return target
def distribute(out,vb,receipt,stage):
    check(not os.path.lexists(out),'Output directory is taken')
    out.mkdir(parents=True)
    for record in json.loads((ref.parent/'Files.json').read_bytes()):
        rel=record['path'][len('x86_64/'):]
        check('..' not in rel and ':' not in rel and not rel.startswith('/'),'Reference paths')
        if rel in ('system.img','VerifiedBootParams.textproto'):continue
        origin=ref/rel
        check(sha(origin)==record['sha256'],'Changed input '+rel)
        target=out/rel
        target.parent.mkdir(exist_ok=True,parents=True)
        with origin.open('rb') as a,target.open('xb') as b:shutil.copyfileobj(a,b,4*MiB)
        check(sha(target)==record['sha256'],'Output '+rel)
    put(out/'VerifiedBootParams.textproto',receipt['boottext'])
    report=build(x86(ref),stage/'product.img',vb,out/'system.img')
    check(report['size']==(out/'system.img').stat().st_size,'Image length')
    receipt.update(report)
    put(stage/'delivery.json',json.dumps(receipt,indent=2,ensure_ascii=False)+'\n')
    say('PASS rebuilt Android 17 product',receipt['version'],len(receipt['packages']),'APKs',report['size'],'bytes')
def sign(stage,data):
    binary,params,verification=boot.seal(w/'avbtool.py',ref,parts/'vbmeta.img',stage/'product.img',w/'signing/emulator.pem',data['fingerprint'])
    put(stage/'new-vbmeta.img',binary)
    data['boottext']=params
    data['avb']=verification
    put(stage/'signed.json',json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    return binary
def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('version')
    parser.add_argument('--complete',action='store_true')
    parser.add_argument('--blank',action='store_true')
    parser.add_argument('--overrides',type=Path)
    parser.add_argument('--start',choices=['prepare','sign','assemble'],default='prepare')
    a=parser.parse_args()
    stage=a.stage
    for f in (a.output,stage):
        check(f.is_absolute() and f.resolve()==f and (f.is_relative_to(w) or f.is_relative_to(Path(os.environ['NU_DISK'])) or f.is_relative_to(Path(os.environ['NU_TEMP_DISK'])/'stages')) and f.drive in ('C:','D:','E:'),'Use a dedicated build folder')
    check(re.fullmatch(r'NU17[0-9A-Z]{2,12}',a.version),'Bad product revision')
    check(sha(x86(ref))=='9ff93858f8162f25ba9b087ccd867a9332763ae9c6ac189eebc0068eec76e759','System image changed')
    if a.start=='prepare':
        stage.mkdir(parents=True)
        ident,items=profile(a.complete,a.overrides)
        data=config(stage,ident,a.version,items)
        prepare(stage,items,parts/'blank.img' if a.blank else None)
    if a.start!='assemble':
        data=json.loads((stage/'nu-product.json').read_bytes())
        check(data['version']==a.version,'Unexpected build')
        sign(stage,data)
    data=json.loads((stage/'signed.json').read_bytes())
    check(data['version']==a.version,'Unexpected edition')
    distribute(a.output,(stage/'new-vbmeta.img').read_bytes(),data,stage)
if __name__=='__main__':main()
