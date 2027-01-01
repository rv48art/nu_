"""Observe the supplier's ARM64 virtual bootloader on an isolated test disk.
Always leave the signed images and the firmware binary unchanged. This runs
without any serial input or network. A serial startup message is not a boot
success. No command is entered into the firmware.
"""
from virtual_disk import *
import shutil,time
firmware_hash='d813f62aa0fe5f4ce0c560f56de8c5ed0a271719945efd8bb191820e3ddda0dd'
def prepare(label,mode=None):
    check(mode in (None,'companion'),'Known test setup')
    check(re.fullmatch('(?:fwboot|pair)[0-9]+',label),'Diagnostic name')
    folder=work/'machines'/label
    check(folder.resolve()==folder and work.drive=='D:' and not folder.exists(),'Fresh run')
    check(shutil.disk_usage(work).free>1100*MiB,'Reserve space')
    binary=regular(w/'arm-phone/inputs/cf-tools/bootloader.qemu')
    check(binary.drive=='D:' and binary.stat().st_size==770168 and boot.sha(binary)==firmware_hash,'Cuttlefish ARM64 QEMU firmware')
    reference=regular(work/'machines/armboot1/test.json')
    check(boot.sha(reference)=='878f26e7cf4d91f773db4d4d7b426f7b215a4f0ccf4cc35f92b80221f80fb684','Previous full verification')
    summary=json.loads(reference.read_bytes())
    logical,length=verify_inputs(False)
    for k,(off,n,p,h) in logical.items():
        name=str(p.relative_to(stock)) if p.is_relative_to(stock) else k
        check(summary['logical'][name]==[p.stat().st_size,p.stat().st_mtime_ns,h],'Changed input '+name)
    layout=assemble(folder,logical)
    check(len(layout)==13 and not (folder/'serial.txt').exists(),'Virtual disk proof')
    device='virtio-blk-pci-non-transitional,drive=os,id=virtio-disk0,bootindex=1,serial=NU17CVDLAB'
    args=[bin/'qemu-system-aarch64.exe','-nodefaults','-no-user-config','-no-reboot','-display','none','-nic','none',
          '-monitor','none','-serial','file:serial.txt','-boot','strict=on','-machine','virt,gic-version=3,highmem=off',
          '-cpu','max','-m','1024','-smp','2','-accel','tcg,thread=multi','-device','virtio-gpu-pci,disable-legacy=on,xres=720,yres=1280',
          '-device','virtio-serial-pci-non-transitional,max_ports=24,id=virtio-serial']
    # Preserve the three local logs. There are no console commands or simulated security services.
    for i in range(3):
        dev='hvc'+str(i)
        args+=['-chardev','file,id='+dev+',path='+dev+'.txt','-device','virtconsole,bus=virtio-serial.0,chardev='+dev]
    args+=['-device','virtio-rng-pci-non-transitional','-drive','file=guest.qcow2,if=none,id=os,format=qcow2',
            '-device',device,'-bios',binary]
    extra=None
    if mode=='companion':
        from companion import companion
        extra=companion(folder,length)
        args[args.index('-m')+1]='2048'
        args+=['-drive','file=settings/companion.qcow2,if=none,id=settings,format=qcow2','-device','virtio-blk-pci-non-transitional,drive=settings,id=virtio-disk1,serial=NU17CVDENV']
    return folder,args,extra
def probe(label,mode=None):
    folder,args,extra=prepare(label,mode)
    start=time.monotonic()
    report=folder/'serial.txt'
    def read():
        if not report.exists():return ''
        check(report.stat().st_size<16*MiB,'Serial log size')
        return report.read_text('utf8',errors='replace')
    reason='Time limit'
    with (folder/'result.txt').open('xb') as f:
        child=sp.Popen(args,cwd=folder,stdin=sp.DEVNULL,stdout=f,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW)
        try:
            while child.poll() is None and time.monotonic()-start<180:
                time.sleep(3)
                current=read()
                if shutil.disk_usage(work).free<850*MiB:
                    reason='Reserve local space';break
                if 'Starting kernel ...' in current and 'Run /init as init process' in current:
                    reason='Kernel startup observed';break
                if len(current)>11000 and current.endswith('=> '):
                    reason='Firmware waiting for input';break
            if child.poll() is not None:reason='QEMU exit '+str(child.returncode)
        finally:
            if child.poll() is None:child.terminate()
            child.wait(timeout=45)
    console=read()
    lines=[line.strip()[:230] for line in console.splitlines() if line.strip()]
    summary=dict(test=label,companion=extra,firmware_sha256=firmware_hash,board='QEMU virt',private_build=version,
                 guest_args_from_firmware=True,network=False,input_sent=False,direct_kernel=False,
                 manufacturer_firmware=False,hardware=False,host_services=False,
                 elapsed=round(time.monotonic()-start),observation=reason,firmware_started='U-Boot ' in console,
                 kernel_started='Starting kernel ...' in console,android_init='Run /init as init process' in console,
                 log_digest=boot.sha(report) if report.exists() else None)
    (work/'out'/(label+'.json')).write_text(json.dumps(summary,indent=2)+'\n','ascii')
    print(reason)
    print(*lines[:8],*lines[-12:],sep='\n')
    if not console:print((folder/'result.txt').read_text('utf8',errors='replace')[-670:])
    check(summary['firmware_started'],'No firmware banner')
    check(summary['kernel_started'] and summary['android_init'],'Inspect firmware output. No OS success is assumed.')
if __name__=='__main__':probe(*sys.argv[1:])
