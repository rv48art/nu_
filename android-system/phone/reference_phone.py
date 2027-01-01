#!/usr/bin/env python3
"""Check or run the private nu_ reference phone on a prepared ARM64 Cuttlefish host."""
# SPDX-License-Identifier: GPL-3.0-or-later
import argparse,hashlib,json,os,platform,shutil,stat,subprocess,sys,tarfile,zipfile
from pathlib import Path,PurePosixPath
base=Path(__file__).resolve().parent
device='nu_OS-Android17-ARM64-Cuttlefish-NU17P01-r2.zip'
host='cvd-host_package-arm64.tar.gz'
files={device:('9cef19dedc90e14877d5e12ca9e7accc73fd8d82d17f82f5c2a793d077c45787',3844673416),
       host:('9ed4d0968e8710300d2aef3c7b3d73228528a517e13956c4082ae77f732b9b1b',785835680)}
def require(test,description):
    if not test:raise RuntimeError(description)
def digest(file):
    h=hashlib.sha256()
    with file.open('rb') as r:
        for chunk in iter(lambda:r.read(4*1024**2),b''):h.update(chunk)
    return h.hexdigest()
def locate(name):
    places=[base/name]
    if len(base.parents)>=3:places.append(base.parents[2]/'assets/Android 17/Cuttlefish'/name)
    match=next((f for f in places if f.is_file() and not f.is_symlink()),None)
    require(match,'Put '+name+' next to this script.')
    h,size=files[name]
    require(match.stat().st_size==size and digest(match)==h,'Check failed for '+name)
    print('Verified',name,flush=True)
    return match
def checked(path):
    name=PurePosixPath(path)
    require(not name.is_absolute() and '..' not in name.parts and '\\' not in path and '\0' not in path,'Invalid archive member')
    return name
def archives():
    z,t=locate(device),locate(host)
    with zipfile.ZipFile(z) as images:
        names=images.namelist()
        require(len(names)==len(set(names)) and {'boot.img','super.img','vbmeta.img','vbmeta_system.img'}<=set(names),'Incomplete images')
        for k in images.infolist():
            require(len(checked(k.filename).parts)==1 and not stat.S_ISLNK(k.external_attr>>16),'Invalid image path')
    with tarfile.open(t,'r:gz') as bundle:
        names=set()
        for item in bundle:
            name=str(checked(item.name))
            require(item.isfile() or item.isdir() or item.issym() or item.islnk(),'Unexpected special file')
            names.add(name)
        require('bin/launch_cvd' in names and 'bin/stop_cvd' in names,'Cuttlefish utilities missing')
    return z,t
def owned(d):
    require(d.is_dir() and d.resolve()==d and d.stat().st_uid==os.getuid() and stat.S_IMODE(d.stat().st_mode)&0o077==0,
            'Use a private working directory owned by the current Linux user.')
def launch(action,d):
    require(sys.platform=='linux' and platform.machine() in ('aarch64','arm64'),'Requires ARM64 Linux with the Cuttlefish host packages. Windows uses the separate emulator edition.')
    require(os.geteuid()!=0,'Use a normal host account.')
    require(d.is_absolute() and d.resolve()==d and not any(k.isspace() for k in str(d)),'Choose a local absolute path without spaces or symlinks.')
    marker=d/'nu-reference.json'
    if action=='start':
        require(os.access('/dev/kvm',os.R_OK|os.W_OK),'The host must provide KVM access.')
        if not d.exists():
            require(hasattr(tarfile,'data_filter'),'Update to a Python version with the secure tar extraction filter.')
            require(d.parent.is_dir() and shutil.disk_usage(d.parent).free>=28*1024**3,'Choose a location with 28 GiB available for the virtual phone.')
            z,t=archives()
            d.mkdir(mode=0o700);owned(d)
            with tarfile.open(t,'r:gz') as bundle:bundle.extractall(path=d,filter='data')
            with zipfile.ZipFile(z) as bundle:
                for item in bundle.infolist():
                    require(not (d/item.filename).exists(),'Existing image file')
                    with bundle.open(item) as src,(d/item.filename).open('xb') as dst:shutil.copyfileobj(src,dst,4*1024**2)
            receipt=dict(build=files[device][0],host=files[host][0],launch=digest(d/'bin/launch_cvd'),stop=digest(d/'bin/stop_cvd'))
            with marker.open('x') as out:json.dump(receipt,out)
    owned(d)
    require(marker.is_file() and not marker.is_symlink() and marker.stat().st_size<2048,'Not a nu_ reference directory. Choose a new location.')
    receipt=json.loads(marker.read_text())
    require(receipt['build']==files[device][0] and receipt['host']==files[host][0],'Mismatch in virtual phone version')
    script=d/('bin/launch_cvd' if action=='start' else 'bin/stop_cvd')
    require(d in script.resolve(strict=True).parents and digest(script)==receipt['launch' if action=='start' else 'stop'],'Cuttlefish utility has changed.')
    env=dict(os.environ,HOME=str(d),ANDROID_HOST_OUT=str(d),ANDROID_PRODUCT_OUT=str(d))
    for k in ('ANDROID_SERIAL','ADB_SERVER_SOCKET','ANDROID_ADB_SERVER_PORT','CUTTLEFISH_INSTANCE'):env.pop(k,None)
    subprocess.run([script]+(['--daemon','--report_anonymous_usage_stats=n'] if action=='start' else []),env=env,cwd=d,check=True)
    if action=='start':print('Open https://localhost:8443 on the host. Choose nu_ Home inside this virtual Android phone.')
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['check','start','stop'])
    parser.add_argument('--work',type=Path,default=Path.home()/'nu-reference-NU17P01')
    args=parser.parse_args()
    if args.action=='check':
        archives()
        print('Both archives are intact. No VM was started.')
    else:
        os.umask(0o077)
        launch(args.action,args.work)
if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,ValueError,KeyError,subprocess.SubprocessError,tarfile.TarError,zipfile.BadZipFile) as exc:
        print('nu_ OS  / ',exc,file=sys.stderr);sys.exit(1)
