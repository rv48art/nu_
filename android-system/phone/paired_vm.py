"""Boot the original Cuttlefish firmware and service on isolated virtual hardware.

Test only. No physical target, host listener, OEM credentials, serial input,
external disk, network card or ADB session. The support VM is an ARM Linux
guest containing the unmodified Cuttlefish service from build 17174557.
"""
from firmware_test import *
import provider_vm as provider,provider_files as files,virtual_channels as ports
from contextlib import ExitStack
def room(mib,commit):
    import ctypes as c
    class Totals(c.Structure):
        _fields_=[('size',c.c_uint32),('load',c.c_uint32)]+[(s,c.c_ulonglong) for s in ('total','free','swap','available','virtual','unused','extra')]
    b=Totals();b.size=c.sizeof(Totals)
    check(c.windll.kernel32.GlobalMemoryStatusEx(c.byref(b)),'Memory check')
    return b.free>mib*MiB and b.available>commit*MiB
def host_command(hostprefix,service):
    code,items=provider.host_image(service,True)
    cpio=service/'init.cpio'
    cpio.write_bytes(provider.machine.build('arm64',code,items,()))
    kernel=provider.machine.tools/'arm64/vmlinuz-6.12.117+deb13-cloud-arm64'
    cmd=[bin/'qemu-system-aarch64.exe','-nodefaults','-no-user-config','-no-reboot','-display','none','-nic','none','-monitor','none','-serial','file:host.txt',
         '-machine','virt,gic-version=3','-m','640','-smp','2','-cpu','max','-accel','tcg,thread=multi','-device','virtio-rng-pci',
         '-device','virtio-serial-pci-non-transitional,max_ports=10,id=service']
    for i,channel in enumerate(ports.order,1):
        name=ports.local_name(hostprefix,channel)
        cmd+=['-chardev',f'pipe,id=port{i},path={name}','-device',f'virtserialport,bus=service.0,nr={i},chardev=port{i},name=org.nu.virtual.{i}']
    cmd+=['-kernel',kernel,'-initrd',cpio,'-append','console=ttyAMA0 earlycon=pl011,0x9000000 panic=2 loglevel=4 rdinit=/init']
    return cmd
def guest_command(cmd,prefix):
    at=cmd.index('virtio-rng-pci-non-transitional')-1
    extra=[]
    for number in range(3,20):
        if number in ports.order:backend='pipe,id=hvc'+str(number)+',path='+ports.local_name(prefix,number)
        else:backend='null,id=hvc'+str(number)
        extra+=['-chardev',backend,'-device','virtconsole,bus=virtio-serial.0,chardev=hvc'+str(number)]
    cmd[at:at]=extra
    cmd[cmd.index('-monitor')+1]='stdio'
    cmd+=['-S']
    return cmd
def launch(stack,contact,folder,stem):
    log=stack.enter_context((folder/(stem+'-log.txt')).open('xb'))
    p=sp.Popen(contact,stdin=sp.PIPE,stdout=log,stderr=sp.STDOUT,cwd=folder,creationflags=sp.CREATE_NO_WINDOW)
    def stop():
        if p.poll() is None:p.terminate()
        p.wait(timeout=45)
    stack.callback(stop)
    return p
def content(f):
    if not f.exists():return ''
    check(f.stat().st_size<32*MiB,'Bounded serial capture')
    return f.read_text('utf8',errors='replace')
def diagnose(label,limit=1200):
    check(re.fullmatch('pair[0-9]+',label) and 120<=limit<=3000,'New lab instance')
    host=work/'machines'/(label+'-support')
    check(host.resolve()==host and not host.exists() and work.resolve()==work and work.drive=='D:','Host workspace')
    folder,command,extra=prepare(label,'companion')
    host.mkdir()
    host_id,phone_id=ports.identity(),ports.identity()
    support=host_command(host_id,host)
    mobile=guest_command(command,phone_id)
    meta=dict(test=label,host_file_sha256=files.host_hash,provider_sha256=files.exe_hash,firmware_sha256=firmware_hash,host_disk=extra,
        provider_ports=ports.order,hardware=False,serial_input=False,network=False,manufacturer_firmware=False,
        kernel_direct=False,production_boot=False,build=version,vm='Two QEMU ARM64 virtual machines')
    start=time.monotonic()
    def elapsed():return round(time.monotonic()-start)
    with ExitStack() as stack:
        wire=stack.enter_context(ports.Wires())
        support_process=launch(stack,support,host,'setup')
        wire.attach(host_id,support_process)
        print('Support VM connected',elapsed(),flush=True)
        host_log=host/'host.txt'
        while support_process.poll() is None and elapsed()<104:
            if 'NU-OFFICIAL-PROVIDER-ALIVE' in content(host_log):break
            time.sleep(2)
        check('NU-OFFICIAL-PROVIDER-ALIVE' in content(host_log) and support_process.poll() is None,'ARM64 service startup')
        print('Vendor service started',elapsed(),flush=True)
        check(room(2900,4700),'Reserve Windows memory before starting the phone')
        phone=launch(stack,mobile,folder,'monitor')
        wire.attach(phone_id,phone)
        wire.link()
        def control(text):
            try:phone.stdin.write((text+'\n').encode('ascii'));phone.stdin.flush()
            except (BrokenPipeError,OSError):pass
        print('Connected local QEMU endpoints',elapsed(),flush=True)
        control('cont')
        reason='Time limit';t=15;boot=None
        while elapsed()<limit:
            time.sleep(3)
            state=elapsed()
            if wire.done.is_set():reason='Virtual serial transport interrupted';break
            if phone.poll() is not None:reason='Phone exited';break
            if support_process.poll() is not None or 'NU-SERVICE-STOP' in content(host_log):reason='Support VM exited';break
            if not room(390,980):reason='Memory reserve';break
            if shutil.disk_usage(work).free<845*MiB:reason='Storage reserve';break
            serial=content(folder/'serial.txt')
            kernel=serial+content(folder/'hvc0.txt')
            if state>=t:
                t=state+45
                print('Time',state, 'serial length',len(serial), 'kernel',bool('Starting kernel ...' in serial),
                      'android',bool('init first stage' in kernel),'provider',support_process.poll() is None,flush=True)
                if state>=160 and 'Starting kernel ...' in serial:control('screendump frame'+str(state)+'.ppm')
            if 'Kernel panic - not syncing:' in kernel:reason='Review kernel';break
            if 'Boot is finished' in kernel or 'sys.boot_completed=1' in kernel:
                if boot is None:boot=state;control('screendump home.ppm')
                elif state>boot+30:reason='Boot signal';break
            if state>240 and 'Starting kernel ...' not in kernel and 'Linux version' not in kernel:
                reason='Firmware did not hand off to kernel';break
        meta.update(observation=reason,host_alive=support_process.poll() is None,seconds=elapsed(),transfer_issues=list(wire.failures),link_activity=wire.connected)
        wire.done.set()
        control('quit')
        try:phone.wait(timeout=13)
        except sp.TimeoutExpired:pass
    output=content(folder/'serial.txt')+content(folder/'hvc0.txt')
    tested=['U-Boot 2025','Android Verified Boot','Starting kernel ...','Linux version','init first stage','init second stage','apexd-bootstrap','bootanim','sys.boot_completed=1']
    meta.update(mentions=[s for s in tested if s in output],log_sha256=files.digest(output.encode('utf8')))
    print('Observed',meta['mentions'],meta['observation'],meta['transfer_issues'],flush=True)
    (work/'out'/(label+'.json')).write_text(json.dumps(meta,indent=2)+'\n','utf8')
    check(boot is not None,'Review the last verified startup step')
if __name__=='__main__':diagnose(sys.argv[1])
