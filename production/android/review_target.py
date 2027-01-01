"""Offline checks for a signed, owner-approved Android 17 target-files ZIP.

Use the manufacturer's authenticated toolchain and public key. No flashing or
private keys. A passing result means ready for device tests, never release approval.
"""
import argparse, datetime, hashlib, json, os, re, stat, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
import nu_rules,unpack_kit as kit
from verify_inputs import digest, rawsha, require, emit, stamp

CANDIDATE='d08e619f948574bddda58f43bc4c2d284f215b41efe9cd9355626341e4e7329d'
FLOOR=datetime.date(2026,12,5)
def reference_pin(touch,controls=False):
    require(type(touch)is bool and type(controls)is bool and not (touch and controls),'Select one ARM64 candidate')
    if controls:
        return kit.controls_module().FACTORY
    return kit.TOUCH_FACTORY if touch else CANDIDATE
def reference(path,touch=False,controls=False):
    require(path.is_file() and path.resolve()==path and path.stat().st_size<256*1024,'Candidate reference')
    data=path.read_bytes()
    require(rawsha(data)==reference_pin(touch,controls),'Select the production candidate, never the QA profile')
    book=json.loads(data)
    require(book['profile']==(kit.controls_module().PROFILE if controls else kit.TOUCH if touch else kit.PROFILE) and len(book['files'])==166,'Retain all 38 candidate apps')
    return book['files']

def entries(z):
    keys=set()
    for item in z.infolist():
        k=item.filename
        p=PurePosixPath(k)
        require(item.orig_filename==k and k and not p.is_absolute() and '..' not in p.parts and '\\' not in k and ':' not in k and
             '\0' not in k and k.rstrip('/')==p.as_posix() and k not in keys and
             not item.flag_bits&1,'Ambiguous member in target set')
        keys.add(k)
    return keys

def file(z,k,maximum=2*1024**3):
    i=z.getinfo(k)
    mode=stat.S_IFMT(i.external_attr>>16)
    require(mode in (0,stat.S_IFREG) and not i.is_dir() and 0<i.file_size<=maximum,'Expected a regular file '+k)
    return i

def installed(z,keys,expected):
    found={k for k in keys if k.startswith(('PRODUCT/app/Nu_','PRODUCT/priv-app/Nu_','PRODUCT/overlay/Nu_')) and
        k.lower().endswith(('.apk','.so'))}
    require(found=={k for k in expected if k.lower().endswith(('.apk','.so'))},'Unexpected or missing nu_ app files')
    for k,h in expected.items():
        with z.open(file(z,k)) as stream:
            require(hashlib.file_digest(stream,'sha256').hexdigest()==h,'Installed file changed '+k)

def properties(z,keys,choices):
    source,=[k for k in choices if k in keys]
    seen={}
    for line in z.read(file(z,source,8*1024**2)).decode('utf-8').splitlines():
        line=line.strip()
        if not line or line.startswith('#') or '=' not in line:continue
        k,v=line.split('=',1)
        if k.endswith('?'):
            k=k[:-1]
            if k in seen:continue
        if k in seen and k.startswith(('ro.','avb_')):require(seen[k]==v,'Conflicting property '+k)
        seen[k]=v
    return seen

def patch(date,minimum,today):
    try:
        value=datetime.date.fromisoformat(date)
        return bool(date==value.isoformat() and minimum<=value<=today)
    except (ValueError,TypeError):return False

def evaluate(system,vendor,misc,device,minimum,today,files,boot):
    require(FLOOR<=minimum<=today,'Select at least the reviewed security patch floor and refresh it for the build date')
    require(re.fullmatch(r'[A-Za-z0-9._-]{1,90}',device) and device not in ('emu64x','generic','generic_arm64'),
            'Select the approved board codename')
    match=(vendor.get('ro.product.vendor.device')==device and
        vendor.get('ro.product.cpu.abilist64',vendor.get('ro.vendor.product.cpu.abilist64',
        system.get('ro.product.cpu.abilist64',''))).split(',')[0]=='arm64-v8a' and
        system.get('ro.build.version.sdk')=='37' and system.get('ro.build.version.release')=='17')
    user=system.get('ro.build.type')=='user' and system.get('ro.build.tags')=='release-keys'
    for group in (system,vendor):
        for k,v in group.items():
            if k.endswith('.build.type'):user=user and v=='user'
            if k.endswith('.build.tags'):user=user and v=='release-keys'
            if k.endswith('.fingerprint'):user=user and 'test-keys'not in v and 'dev-keys'not in v and ':userdebug/' not in v
    # Our common minimum is a conservative nu_ readiness check. Vendors set partition dates.
    dates=patch(system.get('ro.build.version.security_patch'),minimum,today) and patch(
        vendor.get('ro.vendor.build.security_patch'),minimum,today)
    required={'ro.secure':'1','ro.debuggable':'0','ro.adb.secure':'1'}
    secure=misc.get('avb_enable')=='true' and all(
        {q[k]for q in (system,vendor)if k in q}=={v} for k,v in required.items())
    secure=secure and all('adb' not in {token.strip().lower() for token in q.get('persist.sys.usb.config','').split(',')} and
        q.get('ro.kernel.qemu','0')=='0' for q in (system,vendor))
    return nu_rules.decide('android/Target',handset=match,user_build=user,current=dates,locked_config=secure,
        files=files,signed_boot=boot)

def trusted(p,h,label):
    require(p.is_absolute() and p.resolve()==p and p.is_file() and re.fullmatch('[a-f0-9]{64}',h)
        and digest(p)==h,'Check the approved '+label)

def image_checks(verified,details,partitions,minimum,today,system_date,vendor_date):
    for name in sorted(partitions):
        require(re.search(r'(?m)^'+re.escape(name)+r': Successfully verified [a-z0-9]+ hash(?:tree)? of ',verified),
            'Review AVB coverage of '+name)
    dates={}
    for info in details:
        for part,value in re.findall(r"(?m)^\s*Prop: com[.]android[.]build[.]([a-z0-9_]+)[.]security_patch -> '([^']+)'\s*$",info):
            if part not in partitions:continue
            require(part not in dates or dates[part]==value,'Conflicting security patch on '+part)
            require(patch(value,minimum,today),'Review partition patch '+part)
            dates[part]=value
    require({'boot','system','vendor','product'}<=set(dates),'Verify the boot, system, vendor and product security patch claims')
    require(dates['system']==system_date and dates['vendor']==vendor_date,'Property and AVB security dates differ')
    return dates

def avb(z,keys,folder,tool,tool_sha,public,key_sha,rollback,minimum,today,system_date,vendor_date):
    trusted(tool,tool_sha,'avbtool')
    trusted(public,key_sha,'AVB public key')
    require(public.stat().st_size<=32768 and re.fullmatch(br'-----BEGIN PUBLIC KEY-----\r?\n[A-Za-z0-9+/=\r\n]+-----END PUBLIC KEY-----\s*',
        public.read_bytes()),'Use only a public SPKI PEM')
    require(folder.resolve()==folder and folder.is_dir() and 0<=rollback<2**64,'Use signed images and the approved rollback floor')
    # Bind every file visible to avbtool to the same signed target archive.
    names=set()
    for p in folder.iterdir():
        require(re.fullmatch('[a-zA-Z0-9_-]+[.]img',p.name) and p.resolve()==p and p.is_file(),
                'Use a directory containing only the target image files')
        k='IMAGES/'+p.name
        require(k in keys and file(z,k,128*1024**3).file_size==p.stat().st_size,'Image is outside the target set')
        with z.open(k) as stream:require(hashlib.file_digest(stream,'sha256').hexdigest()==digest(p),'Target image differs '+p.name)
        names.add(p.name)
    required={'boot','product','system','vendor'}
    required.update(v for v in ('dtbo','init_boot','vendor_boot','system_ext','odm') if 'IMAGES/'+v+'.img' in keys)
    nodes={k.removeprefix('IMAGES/')for k in keys if re.fullmatch(r'IMAGES/vbmeta(?:_[A-Za-z0-9_]+)?[.]img',k)}
    require(({'vbmeta.img'}|nodes|{v+'.img'for v in required})<=names,'Include the board images and complete vbmeta chain')
    def run(*cmd):
        result=subprocess.run([tool,*cmd],cwd=folder,stdin=subprocess.DEVNULL,timeout=14400,
            capture_output=True,encoding='utf-8',errors='replace')
        require(result.returncode==0,'Check the signed images and official AVB diagnostics')
        return result.stdout
    header=run('info_image','--image',folder/'vbmeta.img')
    require(re.search(r'^Flags:\s+0\s*$',header,re.M) and re.search(r'^Algorithm:\s+SHA(?:256|512)_RSA(?:2048|4096|8192)\s*$',header,re.M),
           'Signed verified boot without disabling flags')
    counter=re.search(r'^Rollback Index:\s+([0-9]+)\s*$',header,re.M)
    require(counter and int(counter[1])>=rollback,'Image rollback index below the board policy')
    verified=run('verify_image','--image',folder/'vbmeta.img','--key',public,'--follow_chain_partitions')
    details=[header]
    for node in sorted(nodes-{'vbmeta.img'}):
        info=run('info_image','--image',folder/node)
        require(re.search(r'^Flags:\s+0\s*$',info,re.M) and re.search(r'^Algorithm:\s+SHA(?:256|512)_RSA(?:2048|4096|8192)\s*$',info,re.M),
                'Review chained vbmeta flags and algorithm')
        require(any(node in line and 'Successfully verified' in line and 'vbmeta struct in' in line for line in verified.splitlines()),
                'Verify the signed chain to '+node)
        details.append(info)
    dates=image_checks(verified,details,required,minimum,today,system_date,vendor_date)
    return dict(tool_sha256=tool_sha,public_sha256=key_sha,root_rollback_index=int(counter[1]),
        images=sorted(names),partition_patches=dates,verification_log_sha256=rawsha(verified.encode()))

def main(args):
    source=args.target.absolute()
    out=args.receipt.absolute()
    require(source.resolve()==source and source.is_file() and source.suffix=='.zip','Use a signed, local target-files ZIP')
    require(out.suffix=='.json' and out.resolve()==out and not os.path.lexists(out),'Choose a new JSON result')
    touch=getattr(args,'touch',False)
    controls=getattr(args,'controls',False)
    approved=reference(args.reference.absolute(),touch,controls)
    today=datetime.datetime.now(datetime.timezone.utc).date()
    record=dict(began=stamp(),reference=reference_pin(touch,controls),device=args.device,patch_floor=str(args.minimum),
                production_approved=False,hardware_exercised=False)
    initial=source.stat()
    with zipfile.ZipFile(source)as archive:
        keys=entries(archive)
        system=properties(archive,keys,['SYSTEM/build.prop','SYSTEM/system/build.prop','SYSTEM/etc/build.prop'])
        vendor=properties(archive,keys,['VENDOR/build.prop','VENDOR/etc/build.prop'])
        misc=properties(archive,keys,['META/misc_info.txt'])
        record['platform_patch']=system.get('ro.build.version.security_patch')
        record['vendor_patch']=vendor.get('ro.vendor.build.security_patch')
        args1=(system,vendor,misc,args.device,args.minimum,today)
        outcome=evaluate(*args1,False,False)
        if outcome=='inspect-installed-apps':
            installed(archive,keys,approved)
            record['product_files']=len(approved)
            outcome=evaluate(*args1,True,False)
            if args.images:
                require(all((args.avbtool,args.avbtool_sha256,args.public_key,args.public_key_sha256)) and
                    args.minimum_rollback is not None,'AVB verification requires tool, public key pins and rollback floor')
                record['avb']=avb(archive,keys,args.images.absolute(),args.avbtool.absolute(),args.avbtool_sha256,
                    args.public_key.absolute(),args.public_key_sha256,args.minimum_rollback,args.minimum,today,
                    record['platform_patch'],record['vendor_patch'])
                outcome=evaluate(*args1,True,True)
    record.update(decision=outcome,sha256=digest(source),finished=stamp())
    after=source.stat()
    require((initial.st_size,initial.st_ino,initial.st_mtime_ns)==(after.st_size,after.st_ino,after.st_mtime_ns),'Target archive changed')
    print(outcome,emit(out,record))
    return 0 if outcome=='test-on-hardware' else 2

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('reference','target','receipt'):parser.add_argument('--'+key,type=Path,required=True)
    profiles=parser.add_mutually_exclusive_group()
    profiles.add_argument('--controls',action='store_true',help='Require the NU17BOARD38-4P reference throughout')
    profiles.add_argument('--touch',action='store_true',help='Require the NU17BOARD38-4T factory reference')
    parser.add_argument('--device',required=True)
    parser.add_argument('--minimum',type=datetime.date.fromisoformat,required=True)
    parser.add_argument('--images',type=Path)
    parser.add_argument('--avbtool',type=Path)
    parser.add_argument('--avbtool-sha256')
    parser.add_argument('--public-key',type=Path)
    parser.add_argument('--public-key-sha256')
    parser.add_argument('--minimum-rollback',type=int)
    sys.exit(main(parser.parse_args()))
