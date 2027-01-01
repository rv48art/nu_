# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a reproducible Debian 13 package without privileged host tools."""
from pathlib import Path
import hashlib,io,tarfile,lzma
root=Path(__file__).resolve().parent
epoch=1798761600
name='auku-desktop_1.3.0-3_all.deb'
payload={}
prefix='usr/lib/auku-desktop/'
def add(path,blob,mode=0o644):
    assert path not in payload and '..' not in path and not path.startswith('/')
    payload[path]=(blob,mode)
for folder in ('shared','sdk','studio','oidar'):
    for path in sorted((root/folder).rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:
            assert path.resolve().is_relative_to(root)
            add(prefix+path.relative_to(root).as_posix(),path.read_bytes())
for file in ['app.py','engine.py','memory_ui.py','profile_store.py','design.py','auku_.ico','Modelfile.7b','auku_7B.nu','auku_7B.nus','model_ui.py','Focus.nu','Compute.nu','Compute.nus','Focus.nus','compute.py','compute_ui.py','hardware.py','voice.py']:
    add(prefix+file,(root/file).read_bytes())
for file in ['LICENSE','FREEWARE.md','NOTICE.md','README.md']:
    add('usr/share/doc/auku-desktop/'+file,(root/file).read_bytes())
add('usr/share/doc/auku-desktop/copyright',b'nu_ OS / auku_ Desktop. GPL-3.0-or-later. See LICENSE, NOTICE.md and /usr/lib/auku-desktop/sdk/fonts/OFL.txt.\n')
add('usr/bin/auku_',b'#!/bin/sh\nexec /usr/bin/python3 -IB /usr/lib/auku-desktop/app.py\n',0o755)
add('usr/share/applications/art.nu.auku.desktop',b'''[Desktop Entry]
Type=Application
Name=auku_
GenericName=Desktop assistant
Comment=Use local models, select hardware or review a cloud prompt
Exec=auku_
Icon=art.nu.auku
Terminal=false
Categories=Utility;
Keywords=auku;nu;assistant;Ollama;AI;
StartupNotify=false
''')
add('usr/share/icons/hicolor/256x256/apps/art.nu.auku.png',(root/'auku_.png').read_bytes())
size=sum((len(b)+1023)//1024 for b,_ in payload.values())
control=f"""Package: auku-desktop
Version: 1.3.0-3
Architecture: all
Section: utils
Priority: optional
Installed-Size: {size}
Maintainer: nu_ OS <desktop@nu.invalid>
Depends: python3 (>= 3.11), python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, qt6-qpa-plugins, libsodium23, ca-certificates
Recommends: python3-pyside6.qtmultimedia, espeak-ng
Description: auku_ desktop assistant for nu_ OS
 Local Qwen chat via Ollama, native nu_ examples, saved memories and
 device selection, optional voice and reviewed cloud prompts.
 Language model weights and provider credentials are separate.
"""
def pack(entries):
    buff=io.BytesIO()
    with tarfile.open(fileobj=buff,mode='w',format=tarfile.GNU_FORMAT) as tar:
        dirs={str(parent).replace('\\','/') for path in entries for parent in Path(path).parents if str(parent)!='.'}
        for path in sorted(dirs):
            info=tarfile.TarInfo('./'+path+'/');info.type=tarfile.DIRTYPE;info.mode=0o755;info.mtime=epoch
            info.uname=info.gname='root';tar.addfile(info)
        for path,(data,mode) in sorted(entries.items()):
            info=tarfile.TarInfo('./'+path);info.size=len(data);info.mode=mode;info.mtime=epoch
            info.uname=info.gname='root';tar.addfile(info,io.BytesIO(data))
    return lzma.compress(buff.getvalue(),preset=5)
def ar(key,b):
    header=f'{key:<16}{epoch:<12}{"0":<6}{"0":<6}{"100644":<8}{len(b):<10}' + chr(96)+'\n'
    assert len(header)==60
    return header.encode()+b+(b'\n' if len(b)%2 else b'')
md=''.join(f'{hashlib.md5(b,usedforsecurity=False).hexdigest()}  {p}\n' for p,(b,_) in sorted(payload.items()))
a=b'!<arch>\n'+ar('debian-binary',b'2.0\n')+ar('control.tar.xz',pack({'control':(control.encode(),0o644),'md5sums':(md.encode(),0o644)}))+ar('data.tar.xz',pack(payload))
(root/name).write_bytes(a)
print(name,len(a),hashlib.sha256(a).hexdigest())
