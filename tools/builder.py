"""Launch a private, offline build machine on Windows using the verified Debian live kernel."""
from pathlib import Path
from subprocess import run
import sys, os, time, tarfile, argparse
ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
W = Path('.work')
VM = W / 'vm'
QEMU = W / 'tools/qemu/qemu-system-x86_64.exe'
BASE = W / 'downloads/debian-live-13.8.0-amd64-xfce.iso'
LIVE = W / 'boot/live'
DISK = VM / 'build.qcow2'
OUTPUT = VM / 'output.raw'

def cpio(files):
    d = bytearray()
    for i, (name, data) in enumerate(files + [('TRAILER!!!', b'')]):
        n = name.encode() + b'\0'
        d += b'070701' + b''.join(('%08x' % num).encode() for num in
            [i+1000, 0o100755, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(n), 0])
        d += n
        d += bytes(-len(d) % 4)
        d += data
        d += bytes(-len(d) % 4)
    return bytes(d) + bytes(-len(d) % 512)

def prepare():
    VM.mkdir(parents=True,exist_ok=True)
    init = b"""#!/bin/bash
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 HOME=/root TERM=dumb
exec </dev/null >/dev/ttyS0 2>&1
echo 'nu_ builder online'
mount -t tmpfs -o size=256M tmpfs /tmp
mount -t devpts devpts /dev/pts
modprobe virtio_blk
for i in {1..100}; do test -b /dev/vdc && break; sleep .1; done
build(){
    set -Eeuo pipefail
    umask 022
    test "$(cat /sys/block/vda/serial)" = NU-SCRATCH
    test "$(cat /sys/block/vdb/serial)" = NU-RETURN
    test "$(cat /sys/block/vdc/serial)" = NU-SOURCES
    if ! blkid /dev/vda >/dev/null; then mkfs.ext4 -L NU-SCRATCH -q -F /dev/vda; fi
    test "$(blkid -s LABEL -o value /dev/vda)" = NU-SCRATCH
    mount -o noatime /dev/vda /mnt
    mkdir -p /mnt/source
    cd /mnt
    mount -t tmpfs -o size=2G tmpfs source
    tar -xf /dev/vdc -C source
    bash /mnt/source/step.sh
}
( build )
rc=$?
cd /
sync
umount /mnt/source || :
umount /mnt || :
echo "NU-BUILD-RESULT=$rc"
sleep 0.3
echo o >/proc/sysrq-trigger
sleep 5
reboot -f
"""
    hook = b"""#!/bin/sh
case "$1" in prereqs) exit 0;; esac
cp /nu-builder "$rootmnt/nu-builder"
chmod 700 "$rootmnt/nu-builder"
"""
    blob=(LIVE/'initrd.img').read_bytes()
    (VM/'build-initrd').write_bytes(blob+bytes(-len(blob)%4)+cpio([('nu-builder',init),('scripts/init-bottom/zz-nu',hook),('scripts/init-bottom/ORDER',b'/scripts/init-bottom/zz-nu\n/scripts/init-bottom/udev "$@"\n[ -e /conf/param.conf ] && . /conf/param.conf\n/scripts/init-bottom/plymouth "$@"\n[ -e /conf/param.conf ] && . /conf/param.conf\n')]))
    if not DISK.exists():
        run([QEMU.with_name('qemu-img.exe'),'create','-f','qcow2',DISK,'42G'],check=True)
    if not OUTPUT.exists():
        with OUTPUT.open('xb') as f:f.truncate(10*1024**3)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',type=Path)
    parser.add_argument('--add',nargs=2,action='append',default=[])
    parser.add_argument('--mem',default='4352')
    parser.add_argument('--cpus',default='6')
    parser.add_argument('--accel',default='whpx')
    ns=parser.parse_args()
    prepare()
    with tarfile.open(VM/'payload.tar','w') as t:
        t.add(ns.stage,'step.sh')
        for src, dst in ns.add:
            t.add(src,dst)
    log=VM/(ns.stage.stem+'.log')
    cmd=[QEMU,'-L',str(QEMU.parent/'share'),'-no-user-config','-machine','q35','-accel',ns.accel,'-smp',ns.cpus,'-m',ns.mem,'-display','none','-nic','none','-serial',f'file:{log.as_posix()}','-monitor','none','-no-reboot',
         '-kernel', LIVE/'vmlinuz','-initrd',VM/'build-initrd','-append',
         'boot=live console=ttyS0,115200 init=/nu-builder quiet panic=3',
         '-cdrom',BASE]
    for i,(name,path,fmt) in enumerate([('NU-SCRATCH',DISK,'qcow2'),('NU-RETURN',OUTPUT,'raw'),('NU-SOURCES',VM/'payload.tar','raw')]):
        cmd+=['-drive',f'if=none,id=d{i},file={path.as_posix()},format={fmt}'+(',readonly=on' if i==2 else ''),
              '-device',f'virtio-blk-pci,drive=d{i},serial={name}']
    start=time.time()
    print('Running offline build stage',ns.stage,flush=True)
    with log.with_suffix('.host.log').open('wb') as out:
        r=run(cmd,stdout=out,stderr=out)
    print('Elapsed',round(time.time()-start,1),'seconds')
    lines=log.read_text(errors='replace') if log.exists() else ''
    print(lines[-1250:])
    if r.returncode or 'NU-BUILD-RESULT=0' not in lines:
        print(log.with_suffix('.host.log').read_text()[-550:])
        sys.exit(1)

if __name__=='__main__':main()
