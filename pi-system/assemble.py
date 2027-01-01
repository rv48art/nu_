"""Collect shared nu_ sources, system adapters and signatures for each native build."""
from host import *
import adapt
from models import version,modelname,packages
from resolve import core
from machine import check
binroot='usr/lib/nu-os/'
modelhash='73b6897b7c28aea2eb4c60f9cdb5927806998cee4ae1910546db8a6c44bfd85d'
def workers():
    # Build log also records the exact source pin and compiler configuration.
    expected={
      'amd64-nu-dictate':'4a0d137fde6fbacd32f19c460882c6bb394097e2e84a0ae5d2fc0d3e3587c7cb',
      'amd64-nu-model':'d9d1998c6a76187714e549dc6519f7f97e3bcb6354a7c93842d99f92243ab221',
      'arm64-nu-dictate':'136e2b39bc43a764c2a5d56dd1f820d534d789c0e27b2a3f255c5c4da2dcb4e2',
      'arm64-nu-model':'6d0b9f9e8d3c53a2b3fa5e6d5d5c2f3266f22094f628ae3c79ebf5cf248eb8c2',
      'speech-test.wav':'59dfb9a4acb36fe2a2affc14bacbee2920ff435cb13cc314a08c13f66ba7860e'}
    paths={k:w/'workers'/k for k in expected}
    for k,f in paths.items():check(f.resolve()==f and sha(f)==expected[k],'Compiler output '+k)
    return paths
def package(arch):
    check(arch in ('arm64','amd64'),'Architecture')
    return 'nu-os-desktop_'+version+'_'+arch+'.deb'
def config(arch):
    deps=list(core)+['clamav','clamav-freshclam','qt6-wayland','firefox-esr | firefox',
        'nu-auku-data (= '+version+')','libgcc-s1','libc6 (>= 2.40)']
    return f'''Package: nu-os-desktop
Version: {version}
Architecture: {arch}
Maintainer: nu_ OS project <maintainers@nu-os.invalid>
Section: devel
Priority: optional
Depends: {", ".join(deps)}
Recommends: x-terminal-emulator, network-manager-gnome | nm-connection-editor, unattended-upgrades, vlc, speech-dispatcher, sudo
Conflicts: nu-os-workspace
Description: nu_ OS desktop tools with auku_, Guard, Oidar and the nu_ SDK
 A desktop session application for Debian 13 or Raspberry Pi OS.
 Includes the offline studio, native nu_ runtime, game library, two nu_
 games, a local text and voice assistant, media tools, a signature scanner
 and a WireGuard profile importer. Requires a graphical desktop session.
'''.encode()
def link(name,action,group,desc):
    return f'''[Desktop Entry]
Type=Application
Name={name}
Comment={desc}
Exec=/usr/bin/nu_ {action}
Icon=nu-os
Terminal=false
StartupNotify=true
Categories={group};
'''.encode()
def source(arch):
    command=package(arch)
    inputs=workers()
    tree={}
    def include(k,f):
        if isinstance(f,Path):check(f.is_file() and f.resolve()==f and not f.is_symlink(),'Input '+k)
        check(k not in tree and not k.startswith('/') and '..' not in k and all(c not in k for c in '\r\n:\\'),'Unsafe input '+k)
        if k.endswith(('.desktop','.py','.sh','.nu','/copyright')) or k.startswith('usr/bin/'):
            data=f.read_bytes() if isinstance(f,Path) else f
            text=adapt.apply(k,data.decode('utf8').replace('\r\n','\n'))
            if arch=='arm64' and k==binroot+'studio/worker.py':text=adapt.arm_worker(text)
            if k.endswith('.py') or text.startswith('#!/usr/bin/python3'):compile(text,k,'exec')
            f=text.encode()
        tree[k]=f
    for folder in ('sdk','studio','overlay/usr/share'):
        start=dev/folder
        for f in sorted(start.rglob('*')):
            if not f.is_file() or f.name.startswith('.') or '__pycache__' in f.parts:continue
            if f.name in ['SHA256SUMS','nu-file-panel.desktop','nu-terminal-panel.desktop','index.html','actions.py','workercheck','native','curves.json'] and f.parent in (dev/'sdk',dev/'studio',dev/'overlay/usr/share/applications',dev/'overlay/usr/share/doc/nu-os'):continue
            rel=f.relative_to(start).as_posix()
            if folder=='studio' and rel.startswith('Games/Haru/'):continue
            if folder=='studio' and rel in ('haru_library.py','haru_runtime.py'):continue
            target=binroot+folder+'/' if folder!='overlay/usr/share' else 'usr/share/'
            include(target+rel,f)
    for n in ('nu.py','apphost.py','app/Program.java','app/app.c','app/windows_vm.c','app/windows_template.py'):
        include(binroot+'tools/'+n,dev/'tools'/n)
    for n in ('Machine','Nu'):
        include(binroot+'tools/app/'+n+'.java',dev/'mobile/src/art/nu/home'/(n+'.java'))
    include(binroot+'tools/app/mark.xml',dev/'files/android/res/drawable/mark.xml')
    for f in sorted((dev/'shared/auku').glob('*'))+[dev/'oidar/nu/Oidar.nu']:
        if f.suffix in ('.nu','.tsv'):include(binroot+'studio/Assistant/'+f.name,f)
    for f in sorted((dev/'sdk/fonts').glob('*.ttf')):include('usr/share/fonts/truetype/nu-os/'+f.name,f)
    include('usr/share/doc/nu-os/OFL-NuMono.txt',dev/'typography/fonts/OFL.txt')
    include('usr/share/doc/nu-os/index.html',src/'desktop/guide.html')
    include('usr/share/doc/nu-os/LICENSE',dev/'LICENSE')
    include('usr/share/pixmaps/nu-yolk.png',dev/'studio/Games/yolk/brand/wordmark.png')
    include('usr/share/pixmaps/nu-globe.png',dev/'studio/Games/globe/branding/paradise_emblem_light_1024.png')
    include('usr/share/applications/nu-oidar.desktop',link('Oidar','oidar','AudioVideo;Player','Play media and add radio, television and podcast links'))
    include('usr/share/applications/nu-auku.desktop',link('Ask auku_','assistant','Utility','Ask a question, write nu_ or open an app'))
    include('usr/bin/nu_',dev/'overlay/usr/local/bin/nu_')
    for name in ('nu-guard','nu-verify','nu-update','nu-start'):include('usr/bin/'+name,src/'desktop'/name)
    include(binroot+'studio/actions.py',src/'desktop/actions.py')
    include(binroot+'studio/System/GuardStatus.nu',src/'desktop/GuardStatus.nu')
    include(binroot+'edition',('Debian 13 · '+arch+'\n').encode())
    include(binroot+'assistant/inputs.json',dev/'desktop/inputs.json')
    for k in ('nu-dictate','nu-model'):include(binroot+'assistant/'+k,inputs[arch+'-'+k])
    check('usr/share/doc/nu-os/copyright' in tree,'License')
    files={'app/'+k:v for k,v in sorted(tree.items())}
    files['app/DEBIAN/control']=config(arch)
    files['speech.wav']=inputs['speech-test.wav']
    files['arch']=arch.encode()
    files['model.sha256']=(modelhash+'  /tmp/'+modelname+'\n').encode()
    files['name']=command.encode()
    for k in ('compile.sh','check.py','validate.sh','ai.py'):
        files[k]=(src/'desktop'/k).read_bytes()
    seeds=Path(os.environ['NU_WORK']).parent/'security48/b305/payload'
    dv={}
    for n in ('daily','main','bytecode'):
        file=seeds/(n+'.cvd')
        check(file.resolve()==file and file.is_file(),'ClamAV seed')
        files['db/'+file.name]=file
        dv['db/'+file.name]=sha(file)
    files['db/sha256']=''.join(v+'  '+k+'\n' for k,v in dv.items()).encode()
    entries=sum(f.stat().st_size if isinstance(f,Path) else len(f) for f in files.values())
    print('Desktop',arch,len(files),'inputs',entries,'bytes',flush=True)
    return files
if __name__=='__main__':source('amd64');source('arm64')
