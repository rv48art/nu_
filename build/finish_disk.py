# SPDX-License-Identifier: GPL-3.0-or-later
"""Last Calamares job for nu_ OS. Retain the normal mount order on slow encrypted disks."""
import os
import re
import subprocess
from pathlib import Path

def read_mounts():
    # Mount points can have octal escapes in mountinfo. Decode once.
    def decode(text):
        return re.sub(r'\\([0-7]{3})',lambda m:chr(int(m.group(1),8)),text)
    with open('/proc/self/mountinfo',encoding='utf8',errors='surrogateescape') as f:
        return [decode(line.split()[4]) for line in f]

def order(root, mounts):
    if not isinstance(root,str) or not re.fullmatch(r'/tmp/calamares-root-[A-Za-z0-9_-]{5,32}',root):
        raise ValueError('The installer did not provide a private target directory.')
    if mounts.count(root)!=1:
        raise ValueError('The installation root is missing or ambiguous.')
    children=[m for m in mounts if m.startswith(root+'/')]
    if any(os.path.normpath(m)!=m or '..' in m.split('/') for m in children):
        raise ValueError('Unexpected nested mount point.')
    return sorted(children,key=lambda x:(-x.count('/'),x))+[root]

def release(root):
    paths=order(root,read_mounts())
    if os.geteuid()!=0 or os.path.realpath(root)!=root or not os.path.ismount(root) or Path(root).lstat().st_uid:
        raise ValueError('The target needs review before unmounting.')
    for path in paths:
        if path not in read_mounts() or os.path.realpath(path)!=path:
            raise ValueError('The target mount table changed unexpectedly.')
        # Match the live installer for nested bind mounts. Require a normal,
        # completed unmount on the root. Do not ignore EBUSY or a timeout.
        flags=['-v'] if path==root else ['-lv']
        subprocess.run(['/usr/bin/sync'],check=True,timeout=240)
        subprocess.run(['/usr/bin/umount',*flags,'--',path],check=True,timeout=240,
                       stdin=subprocess.DEVNULL,cwd='/')
    if any(p==root or p.startswith(root+'/') for p in read_mounts()):
        raise RuntimeError('A mount remains under the installation target.')
    subprocess.run(['/usr/bin/udevadm','settle','--timeout=90'],check=True,timeout=100)
    subprocess.run(['/usr/bin/sync'],check=True,timeout=240)

def pretty_name():
    return 'Finishing disk writes and unmounting the target…'

def run():
    import libcalamares
    try:
        gs=libcalamares.globalstorage
        root=gs.value('rootMountPoint')
        pools=gs.value('zfsPoolInfo') or []
        if not isinstance(root,str):
            raise ValueError('No target was selected.')
        release(root.rstrip('/'))
        for info in pools:
            name=info.get('poolName','')
            if not name:continue
            if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_.:-]{0,254}',name):
                raise ValueError('Unexpected pool name.')
            subprocess.run(['/usr/sbin/zpool','export',name],check=True,timeout=240)
        libcalamares.utils.debug('nu_ OS completed disk writes. Target mount table is clear.')
        return None
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
        libcalamares.utils.warning('nu_ OS disk finalization failed: '+str(exc))
        return ('Could not finish writing the installation disk.',
                'Keep the disk connected. Review the installer log and target mounts before restarting.')
