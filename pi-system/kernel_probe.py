"""Start the shipped Pi kernels with a minimal test-only initramfs.

Pi 4 uses QEMU's raspi4b with the exact firmware DTB unless an explicitly
labelled console variation is requested. Pi 5 only gets a generic ARM check.
A kernel check does not exercise the Pi boot ROM, first run or graphics.
"""
from machine import *
from card import Card
import stage,gzip,json
sys.path.insert(0,str(src.parent/'sdk'))
import nu_language as n
def digest(b):return hashlib.sha256(b).hexdigest()
def elf(c,name):
    f=c.file(name)
    if len(f)<100:
        link=f.decode()
        check(re.fullmatch(r'lib[a-z]+\.so(\.[0-9]+)+',link),'Local library symlink')
        f=c.file(name.rsplit('/',1)[0]+'/'+link)
    check(f.startswith(b'\x7fELF\x02\x01') and f[18:20]==b'\xb7\0','ARM64 ELF '+name)
    return f
def guard_input(c,updates=None):
    # Use only the scanner and definitions on the installed image. No network
    # or alternative package is available to this kernel test.
    import lts_daily as daily
    from lts_build import g
    prefix='/usr/lib/nu-os/guard-lts/seed/'
    meta=c.file(prefix+'engine.json')
    check(digest(meta)==g.seed_ids['arm64'],'Installed ARM64 seed identity')
    table=json.loads(meta)
    check(table['version']==g.version=='1.4.7' and table['architecture']=='arm64','Installed scanner')
    check(set(table['contents'])=={'bin/clamscan','bin/sigtool','lib/libclamav.so.12','lib/libclammspack.so.0'},'Scanner file set')
    files=[]
    for name,pin in table['contents'].items():
        data=elf(c,prefix+name)
        check(digest(data)==pin,'Scanner file '+name)
        files.append((name,0o100755,data))
    db=c.file('/var/lib/clamav/daily.cvd')
    if updates is None:
        source=daily.feed
        check(source['version']==28224,'Previous database')
    else:
        source=updates
        check(source['version']==28226 and source['verified'] is True and
              source['sha256']=='398f9379d0092ded2c897b599b0868c191309863caac9738d17dadf2b3edbda4','RC4 signed daily')
    check(len(db)==source['bytes'] and digest(db)==source['sha256'],'Daily file from image')
    files.extend([('db',0o40755,b''),('db/daily.cvd',0o100644,db),
                  ('lib/libgcc_s.so.1',0o100755,elf(c,'/usr/lib/aarch64-linux-gnu/libgcc_s.so.1'))])
    return files
def boot_payload(c,version,pages,sd,guard=False,*,updates=None):
    items=[(k,0o40755,b'') for k in ('dev','sys','bin','etc','proc','tmp','root','run','lib','target','usr')]
    items+=[('bin/busybox',0o100755,(tools/'arm64/busybox').read_bytes()),('bin/sh',0o120777,b'busybox')]
    for lib in ['ld-linux-aarch64.so.1','libc.so.6','libz.so.1','libzstd.so.1','libcrypto.so.3','libm.so.6']:
        items.append(('lib/'+lib,0o100755,elf(c,'/usr/lib/aarch64-linux-gnu/'+lib)))
    items.extend([('bin/getconf',0o100755,elf(c,'/usr/bin/getconf')),
                  ('native',0o100755,elf(c,'/usr/lib/nu-os/sdk/native'))])
    sample=c.file('/usr/lib/nu-os/studio/Programs/Signal.nu')
    code=n.compile_text(sample.decode('utf8'))
    check(n.execute(code)==[49.0,8.0] and n.execute(n.compile_text(n.notation(sample.decode('utf8'))))==[49.0,8.0],'Signal')
    items.extend([('Signal.nu',0o100644,sample),('Signal.nuc',0o100644,code)])
    check(re.fullmatch(r'[a-z0-9._+-]+',version) and pages in (4096,16384),'Kernel test values')
    script=r'''#!/bin/sh
/bin/busybox --install -s /bin
export PATH=/bin HOME=/root TERM=dumb LC_ALL=C
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs devtmpfs /dev
# QEMU can omit the Pi's full console and clock devices. Use the existing
# early console for the test log when the normal TTY is unavailable.
if test -e /dev/kmsg && grep -q 'keep_bootcon' /proc/cmdline;then
    echo 7 >/proc/sys/kernel/printk
    exec </dev/null >/dev/kmsg 2>&1
else
    exec </dev/null >/dev/console 2>&1
fi
finish(){
 sync
 sleep 1
 echo "NU-KERNEL-EXIT $1"
 poweroff -f
 reboot -f
}
trap 'finish fail' EXIT
set -eu
echo "NU-KERNEL-BEGIN $(uname -smr)"
test "$(uname -r)" = '@RELEASE@'
test "$(uname -m)" = aarch64
loader(){ /lib/ld-linux-aarch64.so.1 --library-path /lib "$@"; }
pages=$(loader /bin/getconf PAGESIZE)
echo "NU-KERNEL-PAGES $pages"
test "$pages" = '@PAGES@'
loader /native /Signal.nuc >/tmp/output
cat /tmp/output
test "$(cat /tmp/output)" = "$(printf '49\n8')"
echo NU-KERNEL-NU-PASS
'''.replace('@RELEASE@',version).replace('@PAGES@',str(pages))
    if guard:
        items.extend(guard_input(c,updates))
        # Both simulated board kernels can start without an RTC. Seed the disposable initramfs
        # from current host UTC without touching the image or the host clock.
        # Space early-console markers so /dev/kmsg does not lose the verdict.
        if sd:script+="\nsleep 6\n"
        when=int(time.time())
        script+="\n/bin/busybox date -u -s @%d >/dev/null\n"%when
        script+='test "$(date -u +%%s)" -ge %d\necho NU-KERNEL-UTC "$(date -u +%%s)"\n'%when
        script+=r'''
export LD_LIBRARY_PATH=/lib
loader /bin/clamscan --version --database=/db >/tmp/engine
cat /tmp/engine
grep -q '^ClamAV 1[.]4[.]7/28224/' /tmp/engine
loader /bin/sigtool --info /db/daily.cvd >/tmp/info
grep -qFx 'Version: 28224' /tmp/info
grep -qF 'Verification OK' /tmp/info
grep -E '^(Version:|Verification OK)' /tmp/info
echo NU-KERNEL-GUARD-PASS 1.4.7 28224
'''
        if updates is not None:
            check(script.count('28224')==3,'Three daily assertions')
            script=script.replace('28224',str(updates['version']))
    if sd:
        if guard:
            script+=r'''
unset LD_LIBRARY_PATH
sleep 6
'''
        script+=r'''
for i in $(seq 1 32);do
    ls /dev/mmcblk*p2 >/dev/null 2>&1 && break
    sleep 1
done
cat /proc/partitions
set -- /dev/mmcblk*p2
test "$#" = 1 && test -b "$1"
mount -t ext4 -o ro,noload,noatime "$1" /target
grep 'VARIANT_ID=nu-pi' /target/etc/os-release
cmp /native /target/usr/lib/nu-os/sdk/native
cmp /Signal.nu /target/usr/lib/nu-os/studio/Programs/Signal.nu
chroot /target /usr/bin/getconf PAGESIZE
echo NU-KERNEL-CARD-PASS
umount /target
'''
    script+='''
trap - EXIT
finish pass
'''
    items.append(('init',0o100755,script.encode('utf8')))
    return initramfs(items)
def execute_kernel(label,vm,args,timeout):
    log=w/'logs'/(label+'-console.txt')
    check(log.resolve()==log and not log.exists(),'Fresh console')
    start=time.monotonic()
    with log.open('xb') as f:
        child=sp.Popen([bin/'qemu-system-aarch64.exe','-no-user-config','-nodefaults','-display','none','-monitor','none','-no-reboot','-nic','none','-serial','stdio',*args],
                     stdin=sp.DEVNULL,stderr=sp.STDOUT,stdout=f,cwd=vm,creationflags=sp.CREATE_NO_WINDOW)
        try:
            while child.poll() is None and time.monotonic()-start<timeout:
                time.sleep(2)
                with log.open('rb') as r:
                    r.seek(max(0,log.stat().st_size-8192));tail=r.read()
                if b'NU-KERNEL-EXIT ' in tail or b'Kernel panic - not syncing:' in tail:
                    try:child.wait(timeout=8)
                    except sp.TimeoutExpired:pass
                    break
        finally:
            if child.poll() is None:child.terminate()
            child.wait(timeout=40)
    text=log.read_text('utf8',errors='replace')
    print(text[-1300:],flush=True)
    return text,round(time.monotonic()-start,1)
def card_release(profile,meta):
    from lts_build import g,ed
    import lts_daily as daily
    check(re.fullmatch(r'pi-guard[1-9][0-9]?',profile),'Guard profile')
    if profile in ('pi-guard3','pi-guard4'):
        if profile=='pi-guard4':
            from guard_service import ed
        else:
            from volt_build import ed
        check(meta['version']['arch']=='arm64' and set(meta.get('games',{}))=={'yolk-volt','yolk-volt-1bit'},'Original games on the card')
        expected={'yolk-volt':('ad2aa3595491206b082bc9dc6dac3f626a0cfb876c2a1ea4e4750cb81c038e19',103),
                  'yolk-volt-1bit':('d38ddb22e306c9df9c44376dd908ffb72b842402113650eb6919e1e342d7ffb8',175)}
        for key,row in meta['games'].items():
            check((row['sha256'],row['assets'])==expected[key] and row['version']==('1.0' if key=='yolk-volt' else '2.0'),'Pack on the card')
    else:
        check('games' not in meta and profile in ('pi-guard1','pi-guard2'),'Prior release')
    check(meta['engine_manifest']==g.seed_ids['arm64'] and meta['daily']==daily.feed and meta['version']['version']==ed,'Updated Pi profile')
    return ed
def run(label,profile='pi-profile3'):
    check(re.fullmatch(r'(raspi4|virt5)-[0-9]+',label) and re.fullmatch(r'pi-(?:profile[0-9]+|guard[1-9][0-9]?)',profile),'Kernel test name')
    check(w.resolve()==w and w.drive=='D:' and src.resolve()==src,'Test storage')
    vm=w/'machines'/label
    check(vm.resolve()==vm and not vm.exists(),'Fresh VM')
    revision=profile.startswith('pi-guard')
    if revision:
        import lts_source_card,capacity
        disk=lts_source_card.image(profile)
        lts_source_card.valid(disk)
        reservation=2048 if label.startswith('raspi4-') else 1024
        capacity.ready(reservation,2000)
    else:
        disk=stage.img
        check(disk.resolve()==disk and disk.is_relative_to(w/'out') and disk.stat().st_nlink==1 and disk.stat().st_size==10116661248,'Image backing file')
    before=disk.stat()
    vm.mkdir()
    meta=json.loads((w/'out'/(profile+'.json')).read_bytes())
    if revision:
        from lts_build import g
        import lts_daily as daily
        card_release(profile,meta)
    pi4=label.startswith('raspi4')
    fname,dtname,ver,pages=('kernel8.img','bcm2711-rpi-4-b.dtb','6.18.65+rpt-rpi-v8',4096) if pi4 else ('kernel_2712.img','bcm2712-rpi-5-b.dtb','6.18.65+rpt-rpi-2712',16384)
    c=Card(disk)
    try:
        boot=c.boot(fname);dt=c.boot(dtname)
        check(all(meta['boot_files'][k]['sha256']==digest(data) for k,data in [(fname,boot),(dtname,dt)]),'Boot payload changed')
        image=gzip.decompress(boot)
        check(image[56:60]==b'ARM\x64' and ('Linux version '+ver+' ').encode() in image,'Pi kernel')
        ram=boot_payload(c,ver,pages,pi4,revision)
    finally:c.close()
    (vm/'Image').write_bytes(image);(vm/'init.cpio').write_bytes(ram)
    generic=['-machine','virt,gic-version=3','-cpu','max','-m','1024','-smp','2','-accel','tcg,thread=multi']
    if pi4:
        (vm/'board.dtb').write_bytes(dt)
        sp.run([bin/'qemu-img.exe','create','-q','-f','qcow2','-F','raw','-b',disk,'sd.qcow2','16G'],cwd=vm,
                check=True,creationflags=sp.CREATE_NO_WINDOW,timeout=60)
        args=['-machine','raspi4b','-accel','tcg,thread=multi','-dtb','board.dtb','-drive','if=sd,file=sd.qcow2,format=qcow2']
        console='console=ttyAMA0,115200 earlycon=pl011,mmio32,0xfe201000 keep_bootcon'
    else:
        args=generic
        console='console=ttyAMA0,115200 earlycon=pl011,0x9000000'
    args+=['-kernel','Image','-initrd','init.cpio','-append',console+' loglevel=6 panic=2 rdinit=/init']
    print(label,fname,ver,'page size',pages,'SD overlay',pi4,flush=True)
    if revision:capacity.ready(reservation,2000)
    result,took=execute_kernel(label,vm,args,480)
    for expected in [f'NU-KERNEL-BEGIN Linux {ver} aarch64',f'NU-KERNEL-PAGES {pages}','NU-KERNEL-NU-PASS','NU-KERNEL-EXIT pass']+(['NU-KERNEL-CARD-PASS'] if pi4 else []):
        check(expected in result,'Missing '+expected)
    if revision:
        check('NU-KERNEL-GUARD-PASS 1.4.7 28224' in result and 'NU-KERNEL-EXIT fail' not in result and
              'Virus database timestamp in the future' not in result and 'Verification OK' in result and
              'NU-KERNEL-UTC ' in result,'Installed Guard on the requested kernel')
    check(disk.stat().st_mtime_ns==before.st_mtime_ns and disk.stat().st_size==before.st_size,'Backing image unchanged')
    receipt=dict(test=label,model='raspi4b' if pi4 else 'virt',release=ver,kernel_file=fname,firmware_kernel_sha256=digest(boot),
            kernel_sha256=digest(image),test_initrd_sha256=digest(ram),device_tree=dtname if pi4 else None,device_tree_sha256=digest(dt) if pi4 else None,
            arguments=args,elapsed=took,real_hardware=False,production_init=False,firmware_boot=False,sd_overlay_mounted=pi4,
            page_bytes=pages,nu_output=[49,8],evidence=[l[l.index('NU-KERNEL-'):] for l in result.splitlines() if 'NU-KERNEL-' in l])
    if revision:receipt.update(profile=profile,guard_release=g.version,guard_manifest=g.seed_ids['arm64'],signed_definitions=daily.feed)
    with (w/'out'/(label+'.json')).open('x',encoding='utf8') as f:f.write(json.dumps(receipt,indent=2)+'\n')
    print('PASS kernel and nu_ example',ver,pages,flush=True)
if __name__=='__main__':run(*sys.argv[1:])
