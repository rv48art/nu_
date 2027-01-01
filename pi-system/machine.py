"""Offline test VM. Only regular files from the project, including dedicated Pi test disks."""
from pathlib import Path
import subprocess as sp,time,os,re,hashlib,stat,lzma,sys,struct,io
import payload
w=Path(os.environ['NU_PWORK']);src=Path(os.environ['NU_PI']);tools=w/'tools';bin=tools/'qemu'
def check(b,why):
    if not b:raise ValueError(why)
def initramfs(files):
    out=bytearray()
    for i,(name,mode,data) in enumerate(files+[('TRAILER!!!',0,b'')]):
        n=name.encode('utf-8')+b'\0'
        out+=b'070701'+''.join('%08x'%k for k in (i+1,mode,0,0,2 if stat.S_ISDIR(mode) else 1,0,len(data),0,1,0,0,len(n),0)).encode()+n
        out+=bytes(-len(out)%4);out+=data;out+=bytes(-len(out)%4)
    out+=bytes(-len(out)%512)
    return bytes(out)
def build(arch,code,extra=(),mods=()):
    arm=arch=='arm64'
    root=tools/arch
    items=[(k,0o40755,b'') for k in ('dev','sys','bin','etc','proc','tmp','root','run','lib','newroot','work','target','out')]
    items+=[('bin/busybox',0o100755,(root/'busybox').read_bytes()),('bin/sh',0o120777,b'busybox')]
    names=['virtio_blk',*mods]
    missing=[k for k in names if not (root/(k+'.ko')).is_file()]
    if missing:
        f=next((w/'inputs/pool').glob('linux-image-*_'+arch+'.deb'))
        with payload.unpack(f) as tar:
            for t in tar:
                if not t.isfile():continue
                name=Path(t.name).name
                if name.endswith('.ko.xz') and name[:-6] in missing:
                    payload.save(root/name[:-3],lzma.decompress(tar.extractfile(t).read()))
    for k in names:items.append(('lib/'+k+'.ko',0o100644,(root/(k+'.ko')).read_bytes()))
    script='''#!/bin/sh
/bin/busybox --install -s /bin
export PATH=/bin HOME=/root TERM=dumb LC_ALL=C
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs devtmpfs /dev
exec </dev/null >/dev/console 2>&1
echo "NU-BEGIN $(uname -smr)"
finish(){
 sync
 sleep 1
 echo "NU-END $1"
 poweroff -f
 reboot -f
}
trap 'finish fail' EXIT
set -eu
'''+'\n'.join('insmod /lib/'+k+'.ko' for k in names)+'''
sleep 1
ls /dev/vd* || true
'''+code+'''
trap - EXIT
finish pass
'''
    items.extend(extra)
    items.append(('init',0o100755,script.encode('utf8')))
    return initramfs(items)
def execute(label,code,disks,arch='arm64',memory=600,cpus=2,minutes=8,extra=(),mods=(),accel='tcg',additional=(),outdir=None,icount=False):
    check(re.fullmatch('[a-z0-9-]+',label) and arch in ('arm64','amd64') and 192<=memory<=4096 and 1<=cpus<=4,'VM parameters')
    check(w.resolve()==w and w.drive=='D:' and src.resolve()==src,'Work area')
    vm=outdir or w/'machines'/label
    check(vm.resolve()==vm and vm.is_relative_to(w),'VM home')
    vm.mkdir(parents=True,exist_ok=True)
    file=vm/'init.cpio';image=build(arch,code,extra,mods)
    file.write_bytes(image)
    arm=arch=='arm64'
    emu=bin/('qemu-system-aarch64.exe' if arm else 'qemu-system-x86_64.exe')
    check(accel in ('whpx','tcg') and (not arm or accel=='tcg'),'Acceleration')
    args=[emu,'-no-user-config','-nodefaults','-display','none','-monitor','none','-no-reboot','-nic','none','-serial','stdio','-m',str(memory),'-smp',str(cpus)]
    if arm:
        args+=['-machine','virt,gic-version=3','-cpu','max','-accel','tcg,thread=single' if icount else 'tcg,thread=multi','-device','virtio-rng-pci']
        if icount:
            # Functional tests for CPU-intensive operations. Keep application timeouts.
            # Report wall time separately. This does not measure board performance.
            print('ARM64 functional simulation with QEMU instruction clock, one virtual ns per instruction.',flush=True)
            args+=['-icount','shift=0,sleep=off,align=off']
    else:
        args+=['-machine','pc','-accel',accel,'-L',str(bin/'share')]
        if accel=='tcg':args+=['-cpu','max']
    k=next((tools/arch).glob('vmlinuz-*'))
    args+=['-kernel',k,'-initrd',file,'-append',('console=ttyAMA0 earlycon=pl011,0x9000000' if arm else 'console=ttyS0,115200')+' panic=2 loglevel=4 rdinit=/init']
    for i,(f,ro) in enumerate(disks):
        rc2=False  # Public source builds accept only local scratch files.
        check(f.is_file() and f.resolve()==f and (f.is_relative_to(w) or rc2) and f.stat().st_nlink==1 and (f.suffix in ('.raw','.img','.tar','.iso') or ro and f.parent==w/'out/packages' and f.suffix=='.deb') and not ',' in str(f),'Use a regular image under work')
        if not ro:check((f.is_relative_to(w/'out') or rc2) and f.suffix in ('.raw','.img'),'Check write target')
        args+=['-drive','file='+f.as_posix()+',format=raw,if=none,id=d'+str(i)+',readonly='+('on' if ro else 'off'),'-device','virtio-blk-pci,drive=d'+str(i)]
    args+=list(additional)
    if label.startswith('pi-guard'):
        from capacity import ready
        ready(memory)
    print('VM',label,arch,memory,len(disks),'local image(s)',flush=True)
    start=time.monotonic()
    log=w/'logs'/(label+'-console.txt')
    with log.open('wb') as f:
        p=sp.run(args,stdin=sp.DEVNULL,stderr=sp.STDOUT,stdout=f,cwd=vm,creationflags=sp.CREATE_NO_WINDOW,timeout=60*minutes)
    tail=log.read_text('utf8',errors='replace')[-700:]
    print('guest',p.returncode,round(time.monotonic()-start,1),tail,flush=True)
    check(p.returncode==0 and 'NU-END pass' in tail,'Review virtual machine '+label)
    return log
if __name__=='__main__':
    execute('pi-base',r'''
mount -t ext4 -o ro,noload /dev/vda2 /target
mount --bind /dev /target/dev
mount --bind /proc /target/proc
mount --bind /sys /target/sys
chroot /target /bin/sh -eu -c '
uname -m
dpkg --print-architecture
cat /etc/debian_version
dpkg-query -W python3 raspi-firmware systemd gcc libc6 libssl3t64
/usr/bin/python3 -ISc "import platform,os;print(platform.machine(),os.uname().release)"
'
umount /target/sys /target/proc /target/dev /target
''',[(w/'base-arm64.img',True)],memory=384)
