"""Instrument the unmodified Android ARM64 initramfs on QEMU's ARM virt board.

This is a private integration test. QEMU loads the kernel, signed ramdisks and
verified boot metadata directly. There is no physical bootloader, Cuttlefish
host service stack, network, attached hardware, ADB, host clipboard or file
share. The only writable storage is the lab overlay. Test progress comes from
the guest console and serial logging port.
"""
from virtual_disk import *
from kernel_inputs import digest
import shutil,time
def boot_options(length):
    options={
        'boot_devices':'3f000000.pcie','slot_suffix':'_a',
        'force_normal_boot':'1','fstab_suffix':'cf.ext4.cts','serialno':'NU17ARMVIRT01',
        'bootloader':'nu-lab-direct-kernel','veritymode':'enforcing',
        'vbmeta.size':str(length),'vbmeta.digest':pin,'vbmeta.hash_alg':'sha256',
        'cpuvulkan.version':'4202496','hardware.gralloc':'minigbm',
        'hardware.hwcomposer':'ranchu','hardware.hwcomposer.display_finder_mode':'drm',
        'hardware.hwcomposer.display_framebuffer_format':'rgba',
        'hardware.egl':'angle','hardware.vulkan':'pastel','opengles.version':'196609',
        'lcd_density':'320','console':'ttyAMA0','serialconsole':'0','ddr_size':'2048MB',
        'hypervisor.vm.supported':'0','hypervisor.protected_vm.supported':'0',
        # Cuttlefish's normal remote security HALs. Never substitute a guest
        # test implementation when the external service is unavailable.
        'vendor.apex.com.android.hardware.gatekeeper':'com.android.hardware.gatekeeper.cf_remote',
        'vendor.apex.com.android.hardware.keymint':'com.android.hardware.keymint.rust_cf_remote',
        'vendor.apex.com.android.hardware.graphics.composer':'com.android.hardware.graphics.composer.ranchu',
        'vendor.apex.com.google.emulated.camera.provider.hal':'com.google.emulated.camera.provider.hal',
        'vendor.apex.com.google.cf.vulkan':'com.google.cf.vulkan.pastel'}
    return options
def boot_inputs(folder,length):
    bootpart=pinned(stock/'boot.img','a4fd57d105dbcb918210906f7004ca5034261d8ddf5c4056985bf674b0e40dac')
    check(bootpart[:8]==b'ANDROID!' and struct.unpack_from('<I',bootpart,40)[0]==4,'Boot format')
    kernel=bootpart[4096:4096+struct.unpack_from('<I',bootpart,8)[0]]
    check(digest(kernel)=='58e576d443dd42608f1d0d00367400cb8967bcdde83031ea3b184bbb55bed1a3','Android kernel')
    init=pinned(stock/'init_boot.img','7b27cfbf448d6d4f8c8f823521abdcf5e613877f4d02f7b2c327502a87f11382')
    check(init[:8]==b'ANDROID!' and struct.unpack_from('<I',init,40)[0]==4,'Init format')
    ram=init[4096:4096+struct.unpack_from('<I',init,12)[0]]
    vendor=pinned(stock/'vendor_boot.img','7830b72f14e3f035bce209f5dc7518ed7a5d533fcb803b546ca830ce527dd69a')
    check(vendor[:8]==b'VNDRBOOT' and struct.unpack_from('<II',vendor,8)==(4,2048),'Vendor format')
    header,dtb,addr,table,num,entry,cfg=struct.unpack_from('<IIQIIII',vendor,2096)
    size=struct.unpack_from('<I',vendor,24)[0]
    check(header==2128 and size==19875363 and num==1 and table==entry==108 and cfg==117,'Vendor ramdisk count')
    cmdline=vendor[28:2076].rstrip(b'\0').decode('ascii')
    check(cmdline.endswith('init=/init bootconfig') and 'androidboot.' not in cmdline,'Vendor command line')
    pos=pad(header,2048)
    config_start=sum(pad(n,2048) for n in (header,size,dtb,table))
    vendor_config=vendor[config_start:config_start+cfg]
    check(vendor_config.startswith(b'androidboot.hardware=cutf_cvm\n') and vendor_config.endswith(b'\n'),'Vendor options')
    joined=vendor[pos:pos+size]+ram
    # Match the ARM guest SwiftShader path in the AOSP QEMU manager. No
    # production trust state or manufacturer identity is supplied here.
    options=boot_options(length)
    config=vendor_config+''.join('androidboot.'+k+'='+v+'\n' for k,v in options.items()).encode('ascii')
    config+=b'\0'*(-(len(config)+len(joined))%4)
    trailer=struct.pack('<II',len(config),sum(config)&0xffffffff)+b'#BOOTCONFIG\n'
    img=joined+config+trailer
    check(img[:size]==vendor[pos:pos+size] and img[size:size+len(ram)]==ram and len(img)%4==0,'Unchanged ramdisks')
    (folder/'Image').write_bytes(kernel)
    (folder/'initrd').write_bytes(img)
    return cmdline+' console=ttyAMA0,115200 earlycon=pl011,0x9000000 loglevel=7',dict(kernel=digest(kernel),initrd=digest(img),bootconfig=options,
        vendor_ramdisk_sha256=digest(joined[:size]),generic_ramdisk_sha256=digest(ram))
def stage(label):
    check(re.fullmatch(r'armboot[0-9]+',label) and work.resolve()==work and work.drive=='D:','Test folder')
    folder=work/'machines'/label
    check(not folder.exists() and shutil.disk_usage(work).free>1200*MiB,'Use an unused folder and enough disk space')
    # The first full run reads and hashes every extent. Reuse its exact
    # size, digest and write-time tuple only while those files are untouched.
    baseline=work/'machines/armboot1/test.json'
    if label!='armboot1' and baseline.is_file() and boot.sha(baseline)=='878f26e7cf4d91f773db4d4d7b426f7b215a4f0ccf4cc35f92b80221f80fb684':
        logical,length=verify_inputs(False)
        prior=json.loads(baseline.read_bytes())
        for k,(off,n,p,h) in logical.items():
            name=str(p.relative_to(stock)) if p.is_relative_to(stock) else k
            check(prior['logical'][name]==[p.stat().st_size,p.stat().st_mtime_ns,h],'Recheck the changed image first')
        print('Reusing the full armboot1 image measurement for this boot experiment',flush=True)
    else:logical,length=verify_inputs()
    assemble(folder,logical)
    command,inputs=boot_inputs(folder,length)
    indexed={}
    for file in [folder/'Image',folder/'initrd',folder/'android.vmdk',folder/'guest.qcow2',
                 *folder.glob('*.gpt'),*folder.glob('pad*.bin'),*folder.glob('gap*.vmdk')]:
        regular(file);indexed[file.name]=boot.sha(file)
    facts={str(p.relative_to(stock)) if p.is_relative_to(stock) else k:[p.stat().st_size,p.stat().st_mtime_ns,h] for k,(off,n,p,h) in logical.items()}
    plan=dict(test=label,version=version,command=command,inputs=inputs,pins=indexed,logical=facts)
    with (folder/'test.json').open('x') as out:json.dump(plan,out,indent=2)
    print('Staged',label,inputs['initrd'],flush=True)
def run(label,limit=1200):
    check(re.fullmatch(r'armboot[0-9]+',label) and 90<=limit<=3000,'Trial name or time')
    folder=work/'machines'/label
    check(folder.resolve()==folder and folder.drive=='D:' and shutil.disk_usage(work).free>1650*MiB,'New session and available space')
    plan=json.loads((folder/'test.json').read_bytes())
    check(plan['test']==label and plan['version']==version,'Test profile')
    for f,h in plan['pins'].items():
        check(re.fullmatch('[a-zA-Z0-9_.-]+',f) and (folder/f).parent==folder and boot.sha(regular(folder/f))==h,'Staged file '+f)
    logical,length=verify_inputs(False)
    for k,(off,n,p,h) in logical.items():
        name=str(p.relative_to(stock)) if p.is_relative_to(stock) else k
        check(plan['logical'][name]==[p.stat().st_size,p.stat().st_mtime_ns,h],'Partition changed since staging')
    check(plan['inputs']['bootconfig']['vbmeta.size']==str(length),'Chain length')
    launcher=[bin/'qemu-system-aarch64.exe','-no-user-config','-nodefaults','-display','none','-monitor','stdio',
             '-no-reboot','-nic','none','-serial','file:serial.txt','-machine','virt,gic-version=3,highmem=off',
             '-cpu','max','-m','2048','-smp','3','-accel','tcg,thread=multi',
             '-device','virtio-gpu-pci,disable-legacy=on,xres=720,yres=1280',
             '-device','virtio-serial-pci-non-transitional,max_ports=24,id=virtio-serial']
    for i in range(3):
        device='hvc'+str(i)
        launcher+=['-chardev','file,id='+device+',path='+device+'.txt','-device','virtconsole,bus=virtio-serial.0,chardev='+device]
    launcher+=['-device','virtio-rng-pci-non-transitional','-drive','file=guest.qcow2,if=none,id=os,format=qcow2',
                '-device','virtio-blk-pci-non-transitional,drive=os,serial=NU17CVDLAB',
                '-kernel','Image','-initrd','initrd','-append',plan['command']]
    start=time.monotonic()
    out=work/'logs'/(label+'-console.txt')
    check(not out.exists() and out.resolve()==out,'New evidence folder')
    def logs():
        data=[]
        for name in ['serial','hvc0','hvc2']:
            f=folder/(name+'.txt')
            if f.exists():
                check(f.stat().st_size<160*MiB,'Log size')
                data.append(f.read_text('utf8',errors='replace'))
        return '\n'.join(data)
    reason='Time limit'
    with (folder/'control.txt').open('xb') as ctrl:
        child=sp.Popen(launcher,stdin=sp.PIPE,stdout=ctrl,stderr=sp.STDOUT,cwd=folder,creationflags=sp.CREATE_NO_WINDOW)
        def control(text):
            try:child.stdin.write((text+'\n').encode('ascii'));child.stdin.flush()
            except (BrokenPipeError,OSError):pass
        step=35;started=None
        try:
            while child.poll() is None and time.monotonic()-start<limit:
                time.sleep(4)
                elapsed=round(time.monotonic()-start)
                if shutil.disk_usage(work).free<850*MiB:reason='Reserved disk space';break
                data=logs()
                if elapsed>=step:
                    print('Second',elapsed,data.strip().split('\n')[-1][:160],flush=True);step+=45
                    if elapsed>140 and step%135==35:control('screendump frame'+str(elapsed)+'.ppm')
                if 'Kernel panic - not syncing:' in data:
                    reason='Kernel stopped';break
                if 'sys.boot_completed=1' in data or 'Boot is finished' in data:
                    if started is None:started=elapsed;control('screendump desktop.ppm')
                    elif elapsed>started+45:reason='Boot signal';break
            if child.poll() is not None:reason='QEMU exited '+str(child.returncode)
        finally:
            if child.poll() is None:
                control('quit')
                try:child.wait(timeout=45)
                except sp.TimeoutExpired:child.terminate()
            child.wait(timeout=40)
    data=logs()
    with out.open('x',encoding='utf8') as f:f.write(data)
    slots=['Load bootconfig','Run /init as init process','init first stage started','super','dm-verity','first stage mount',
        'Loading SELinux policy','init second stage started','Starting service','bootanim','zygote','SurfaceFlinger','sys.boot_completed=1']
    summary=dict(test=label,edition=version,emulator='QEMU ARM virt TCG',network=False,manufacturer_firmware=False,
        kernel_direct=True,real_bootloader=False,provider_services=False,physical_hardware=False,
        elapsed=round(time.monotonic()-start),observation=reason,inputs=plan['inputs'],log_sha256=boot.sha(out),
        mentions=[s for s in slots if s.casefold() in data.casefold()])
    (work/'out'/(label+'.json')).write_text(json.dumps(summary,indent=2)+'\n','utf8')
    print(reason,summary['mentions'])
    print(data[-900:])
    if not data:print((folder/'control.txt').read_text('utf8',errors='replace')[-700:])
    check(started is not None,'Inspect the isolated first-boot record.')
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='stage':stage(sys.argv[2])
    elif len(sys.argv)==3 and sys.argv[1]=='run':run(sys.argv[2])
    else:raise SystemExit('Specify stage or run, followed by the test name.')
