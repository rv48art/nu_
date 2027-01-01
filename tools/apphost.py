# SPDX-License-Identifier: GPL-3.0-or-later
"""Build standalone applications from a single nu_ VM program, without running it."""
from __future__ import annotations
import argparse
import getpass
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from xml.sax.saxutils import quoteattr

HERE=Path(__file__).resolve().parent
HOST=HERE/'app'
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'sdk'))
import nu_file
import nu_language as nu
import nu_read

HOST_HASH='c75790054f32e6576c695080707d53dabddf719112e17ac317732e3592a40266'
EXTENSIONS=nu.SOURCE_SUFFIXES | {'.nub','.nuapp'}

def label(value):
    value=value.strip()
    if not 1<=len(value)<=52 or not all(c.isalnum() or c in ' ._-+' for c in value) or not any(c.isalnum() for c in value):
        raise ValueError('Choose a short application title with letters, numbers, spaces or . _ - +')
    return value

def program(source,values):
    """Validate a portable source or bytecode file. Never invoke the program."""
    ext=source.suffix.lower()
    if ext not in EXTENSIONS:raise ValueError('Choose .nu, .nus, .nub or .nuapp')
    if source.is_symlink() or not stat.S_ISREG(source.stat().st_mode):
        raise ValueError('Select a regular program file')
    with source.open('rb') as f:
        if ext=='.nuapp':
            out=io.BytesIO()
            info=nu_file.decode(f,out,suffix='nuapp',max_size=nu.LIMIT)
            ext='.'+info.ext
            if ext not in nu.SOURCE_SUFFIXES and ext!='.nub':
                raise ValueError('Building requires nu_ VM source or bytecode. Use Export original to restore other programs.')
            data=out.getvalue()
        else:data=f.read(nu.LIMIT+1)
    if not 1<=len(data)<=nu.LIMIT:raise ValueError('Use a program up to 1 MiB')
    if ext in nu.SOURCE_SUFFIXES:
        text=nu.source_text(data)
        if text.lstrip().startswith(('# @unit ','# @asset ')):raise ValueError('Use nu_ build or project to emit engine source')
        data=nu.compile_text(text,values)
    elif values:raise ValueError('Bind values when compiling source')
    blob=nu.unpack(data)
    nu.Session(blob)
    return blob

def digest(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def publish(file,dest):
    made=False
    try:
        with file.open('rb') as src,dest.open('xb') as out:
            made=True
            shutil.copyfileobj(src,out)
        if digest(file)!=digest(dest):raise OSError('Export verification failed')
    except BaseException:
        if made:dest.unlink(missing_ok=True)
        raise

def windows(blob,title,out):
    if sys.platform!='win32':raise ValueError('Build an EXE on Windows with the x64 application host')
    import ctypes as c
    from ctypes import wintypes as w
    host=HOST/'base-x64.exe'
    if not host.is_file():raise ValueError('Use the complete Windows developer kit with its application host.')
    if host.resolve()!=host or digest(host)!=HOST_HASH:raise ValueError('Unrecognized application host')
    k=c.WinDLL('kernel32',use_last_error=True)
    def action(name,args,result):
        fn=getattr(k,name);fn.argtypes=args;fn.restype=result;return fn
    begin=action('BeginUpdateResourceW',[w.LPCWSTR,w.BOOL],w.HANDLE)
    update=action('UpdateResourceW',[w.HANDLE,c.c_void_p,c.c_void_p,w.WORD,c.c_void_p,w.DWORD],w.BOOL)
    end=action('EndUpdateResourceW',[w.HANDLE,w.BOOL],w.BOOL)
    with host.open('rb') as f,out.open('xb') as dest:shutil.copyfileobj(f,dest)
    if digest(out)!=HOST_HASH:raise ValueError('Host changed while copying')
    handle=begin(str(out),False)
    if not handle:raise c.WinError(c.get_last_error())
    try:
        for index,data in ((301,blob),(302,title.encode('utf8'))):
            if not update(handle,10,index,0,c.c_char_p(data),len(data)):raise c.WinError(c.get_last_error())
    except BaseException:
        end(handle,True)
        raise
    if not end(handle,False):raise c.WinError(c.get_last_error())
    # Read as data only. Do not execute, register or install the exported application.
    load=action('LoadLibraryExW',[w.LPCWSTR,w.HANDLE,w.DWORD],w.HMODULE)
    find=action('FindResourceW',[w.HMODULE,c.c_void_p,c.c_void_p],w.HANDLE)
    size=action('SizeofResource',[w.HMODULE,w.HANDLE],w.DWORD)
    resource=action('LoadResource',[w.HMODULE,w.HANDLE],w.HANDLE)
    lock=action('LockResource',[w.HANDLE],c.c_void_p)
    release=action('FreeLibrary',[w.HMODULE],w.BOOL)
    module=load(str(out),None,0x02|0x20)
    if not module:raise c.WinError(c.get_last_error())
    try:
        for index,expected in ((301,blob),(302,title.encode('utf8'))):
            item=find(module,index,10)
            if not item or size(module,item)!=len(expected):raise OSError('Missing compiled application data')
            pointer=lock(resource(module,item))
            if not pointer or c.string_at(pointer,len(expected))!=expected:raise OSError('Application contents failed verification')
    finally:release(module)

def android(blob,title,out,*,identifier,version,keystore=None,alias='nu-app',test=False,android_sdk=None,jdk=None):
    if not re.fullmatch(r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){2,7}',identifier) or len(identifier)>120:
        raise ValueError('Choose a lowercase application ID, for example com.example.myapp')
    if identifier.startswith(('art.nu.','android.','com.android.')):raise ValueError('Use your own application namespace')
    if not 1<=version<=2100000000:raise ValueError('Choose a positive version code up to 2100000000')
    if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}',alias):raise ValueError('Invalid key alias')
    if test==bool(keystore):raise ValueError('Choose either --test-key or --keystore for an APK')
    if not android_sdk or not jdk:raise ValueError('Set ANDROID_HOME and JAVA_HOME or provide --android-sdk and --jdk')
    sdk=Path(android_sdk).resolve(strict=True)
    java=Path(jdk).resolve(strict=True)/'bin'
    work=out.parent
    build=sdk/'build-tools/35.0.1'
    plat=sdk/'platforms/android-35/android.jar'
    suffix='.exe' if os.name=='nt' else ''
    for file in (plat,build/'lib/d8.jar',build/'lib/apksigner.jar',build/('aapt2'+suffix),build/('zipalign'+suffix),java/('java'+suffix),java/('javac'+suffix),java/('keytool'+suffix)):
        if not file.is_file():raise ValueError('Missing SDK or JDK tool '+file.name)
    def run(*cmd,password=None):
        child=dict(os.environ)
        for key in ('JAVA_TOOL_OPTIONS','JDK_JAVA_OPTIONS','_JAVA_OPTIONS','CLASSPATH','NU_ANDROID_PASS','NU_APP_PASS'):
            child.pop(key,None)
        child['TEMP']=child['TMP']=str(work)
        if password:child['NU_APP_PASS']=password
        res=subprocess.run(cmd,cwd=work,timeout=240,env=child,stdin=subprocess.DEVNULL,
                           capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if res.returncode:
            if password:raise ValueError('Could not sign application. Check the local key, alias and password.')
            raise ValueError(f'{Path(cmd[0]).name} failed. '+res.stderr.decode('utf8','replace')[:700])
        return res.stdout
    # Controlled, offline platform adapter. Only the title, ID and version are configurable.
    manifest=work/'AndroidManifest.xml'
    manifest.write_text(f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android"
 package="{identifier}" android:versionCode="{version}" android:versionName="1.{version}">
 <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="35"/>
 <application android:allowBackup="false" android:usesCleartextTraffic="false" android:label={quoteattr(title)}
  android:icon="@drawable/mark" android:theme="@android:style/Theme.Material.NoActionBar">
  <activity android:name="art.nu.home.Program" android:exported="true" android:configChanges="orientation|screenSize|smallestScreenSize|keyboardHidden|uiMode">
   <intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter>
  </activity>
 </application>
</manifest>''',encoding='utf8')
    res=work/'res/drawable';res.mkdir(parents=True)
    art=HOST/'mark.xml'
    shutil.copyfile(art if art.is_file() else ROOT/'files/android/res/drawable/mark.xml',res/'mark.xml')
    assets=work/'assets';assets.mkdir()
    (assets/'program.nub').write_bytes(blob)
    for name in ('NuMono-Regular.ttf','OFL.txt'):
        shutil.copyfile(ROOT/'sdk/fonts'/name,assets/name)
    shutil.copyfile(ROOT/'LICENSE',assets/'LICENSE.txt')
    aapt=build/('aapt2'+suffix)
    run(aapt,'compile','--dir',work/'res','-o',work/'res.zip')
    run(aapt,'link','--manifest',manifest,'-I',plat,'-A',assets,'-o',work/'base.apk',work/'res.zip')
    classes=work/'classes';classes.mkdir()
    dex=work/'dex';dex.mkdir()
    runtime=HOST if (HOST/'Machine.java').is_file() else ROOT/'mobile/src/art/nu/home'
    run(java/('javac'+suffix),'--release','8','-proc:none','-g:none','-encoding','UTF-8',
        '-classpath',plat,'-d',classes,HOST/'Program.java',runtime/'Machine.java',runtime/'Nu.java')
    with zipfile.ZipFile(work/'src.jar','w') as archive:
        for f in sorted(classes.rglob('*.class')):archive.write(f,f.relative_to(classes).as_posix())
    jvm=java/('java'+suffix)
    run(jvm,'-Xmx768m','-cp',build/'lib/d8.jar','com.android.tools.r8.D8','--release','--min-api','28',
        '--lib',plat,'--output',dex,work/'src.jar')
    with zipfile.ZipFile(work/'base.apk','a') as z:z.write(dex/'classes.dex','classes.dex',compress_type=zipfile.ZIP_DEFLATED)
    run(build/('zipalign'+suffix),'-P','16','-f','4',work/'base.apk',work/'aligned.apk')
    if test:
        keystore=work/'test-only.p12'
        password=secrets.token_urlsafe(27)
        run(java/('keytool'+suffix),'-genkeypair','-noprompt','-storetype','PKCS12','-keystore',keystore,'-alias',alias,
            '-storepass:env','NU_APP_PASS','-keypass:env','NU_APP_PASS','-dname','CN=nu_ local test only','-keyalg','RSA',
            '-keysize','3072','-validity','30',password=password)
    else:
        keystore=Path(keystore).resolve(strict=True)
        if not sys.stdin.isatty():raise ValueError('Use an interactive terminal for local signing')
        password=getpass.getpass('Local PKCS12 password (never sent or saved) ')
        if not password:raise ValueError('Signing cancelled')
    signer=[jvm,'-jar',build/'lib/apksigner.jar']
    run(*signer,'sign','--ks',keystore,'--ks-type','PKCS12','--ks-key-alias',alias,
        '--ks-pass','env:NU_APP_PASS','--key-pass','env:NU_APP_PASS','--v4-signing-enabled','false',
        '--out',out,work/'aligned.apk',password=password)
    run(*signer,'verify','--verbose',out)
    with zipfile.ZipFile(out,'r') as z:
        if z.read('assets/program.nub')!=blob or z.testzip() is not None:raise ValueError('APK verification failed')

def build(source,destination,*,title=None,values=None,**options):
    source=Path(source).absolute()
    dest=Path(destination).absolute()
    target=dest.suffix.lower()
    if target not in ('.exe','.apk'):raise ValueError('Choose .exe or .apk as the destination')
    if dest.parent.resolve()!=dest.parent or not dest.parent.is_dir() or os.path.lexists(dest):
        raise ValueError('Choose a new file in an existing folder without links')
    title=label(title or source.stem)
    blob=program(source,{} if values is None else values)
    with tempfile.TemporaryDirectory(prefix='nu-build-') as name:
        product=Path(name)/('application'+target)
        if target=='.exe':
            if options.get('test') or options.get('keystore'):raise ValueError('Android signing options are only available for APK builds')
            windows(blob,title,product)
        else:android(blob,title,product,**options)
        publish(product,dest)
    return dict(name=title,format=target[1:],size=dest.stat().st_size,sha256=digest(dest),program=hashlib.sha256(blob).hexdigest())

def cli(args):
    p=argparse.ArgumentParser(prog='nu_ app',description=__doc__)
    p.add_argument('source',type=Path,help='trusted .nu, .nus, .nub, or a .nuapp containing one of these')
    p.add_argument('output',type=Path,help='new .exe for Windows x64, or .apk for Android 9+')
    p.add_argument('--title')
    p.add_argument('--arg',action='append',default=[],metavar='NAME=VALUE')
    p.add_argument('--read',action='append',default=[],metavar='NAME=FILE',help='embed a short text input in the exported app')
    p.add_argument('--id',dest='identifier',metavar='com.example.myapp',help='Android application ID')
    p.add_argument('--version-code',type=int,default=1)
    p.add_argument('--android-sdk',default=os.getenv('ANDROID_HOME') or os.getenv('ANDROID_SDK_ROOT'))
    p.add_argument('--jdk',default=os.getenv('JAVA_HOME'))
    group=p.add_mutually_exclusive_group()
    group.add_argument('--keystore',type=Path,help='local PKCS12 file, using one password for the store and key')
    group.add_argument('--test-key',action='store_true',help='temporary signing key for a single Android test build only')
    p.add_argument('--alias',default='nu-app')
    a=p.parse_args(args)
    try:
        if a.output.suffix.lower()=='.apk' and not a.identifier:p.error('Choose your Android application ID with --id')
        result=build(a.source,a.output,title=a.title,values=nu_read.bind(a.read,nu.arguments(a.arg)),
                     identifier=a.identifier,version=a.version_code,keystore=a.keystore,alias=a.alias,test=a.test_key,
                     android_sdk=a.android_sdk,jdk=a.jdk)
        if a.test_key:print('Test APK only. The temporary key has been discarded. It cannot sign an update.')
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,OSError,EOFError,subprocess.SubprocessError) as error:p.error(str(error))

if __name__=='__main__':cli(sys.argv[1:])
