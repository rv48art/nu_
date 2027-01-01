"""Local read-only VM launcher. The nu_ program selects the session settings.
The host validates the complete personal release and manages native Windows processes.
"""
from pathlib import Path
import argparse,ctypes,hashlib,os,re,stat,subprocess,sys
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent))
import nu_rules as rules
KITSUM='0215556d0bd6e95eddd8a32ed43532d8c727b3862c7a95c7eaffe05adad78d07'
DISCS={'Open':(5264179200,'96aeb95a557f5a33256cc717c1f35b31fd022b26b7ebe760ae72b09b6f03a6ff'),
       'Hardware':(5767888896,'29c7ee8933a102ea22580a3c233d940ef1684a13121543e69be773b68c6cafc8')}
M=2**20

def profile(edition,firmware,light,online,muted=False):
    if edition not in DISCS or firmware not in ('Secure','UEFI','BIOS')or type(light)is not bool or type(online)is not bool or type(muted)is not bool:
        raise ValueError('Choose a listed disc, firmware, memory, network and audio mode.')
    flags=dict(hardware=int(edition=='Hardware'),secure=int(firmware=='Secure'),
               uefi=int(firmware=='UEFI'),light=int(light),online=int(online),muted=int(muted))
    a,b=rules.load('linux/Session')
    nu=rules.nu
    code=nu.compile_text(a,flags)
    check(code==nu.compile_text(b,flags),'The two nu_ session files disagree.')
    values=nu.execute(code)
    check(values==[edition,firmware,3072 if light else 4096,'user,model=virtio-net-pci'if online else 'none',
                   'none' if muted else 'dsound'],
          'Verify the nu_ session rules.')
    return tuple(values)
def check(test,reason):
    if not test:raise ValueError(reason)
def normal(f,kind='file'):
    # Do not follow directory junctions or links out of the verified location.
    flag=getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400)
    check(f.is_absolute()and f.resolve()==f,'Keep the release on a local drive without links.')
    check(not f.is_symlink() and not getattr(f.lstat(),'st_file_attributes',0)&flag,
          'Linked item in the release.')
    check(f.is_file()if kind=='file'else f.is_dir(),'Missing '+f.name)
def stamp(f):
    normal(f)
    t=f.stat()
    return t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns
def check_file(f,h,amount=None,notify=None):
    before=stamp(f)
    check(re.fullmatch('[a-f0-9]{64}',h) and (amount is None or before[2]==amount),'Wrong length of '+f.name)
    digest=hashlib.sha256()
    read=0
    with f.open('rb',buffering=2*M)as fp:
        while part:=fp.read(2*M):
            digest.update(part)
            read+=len(part)
            if notify:notify(read,before[2])
    check(read==before[2]and digest.hexdigest()==h and stamp(f)==before,'Cannot verify '+f.name)
    return before
def locations(folder):
    check(sys.platform=='win32'and folder.is_absolute()and re.fullmatch('[A-Za-z]:',folder.drive)
        and ','not in str(folder)and folder.name=='2.1-rc4','Use a local 2.1-rc4 folder without commas.')
    previous=folder.parent/'2.0-rc4-security1'
    kit=previous/'Linux Desktop/runtime'
    for f in (folder.parent,folder,folder/'Linux',folder/'Linux/Images',previous,previous/'Linux Desktop',kit):normal(f,'folder')
    return kit,previous/'SHA256SUMS'
def catalogue(kit,ledger,update):
    check_file(ledger,KITSUM)
    expected={}
    for line in ledger.read_text('utf8').splitlines():
        hit=re.fullmatch('([a-f0-9]{64})  Linux Desktop/runtime/(.+)',line)
        if hit:
            name=hit[2]
            check(name not in expected and '\\' not in name and not {'.','..',''}.intersection(name.split('/')),
                  'Runtime record')
            expected[name]=hit[1]
    check(len(expected)==390 and len(set(k.casefold()for k in expected))==390,'Check the QEMU package list.')
    check(expected['qemu/qemu-system-x86_64.exe']=='35b741d707d4b2ab7a1d8323491d2980fec3eef36addb693f7000f6edc50463c',
          'Check the QEMU player.')
    states={}
    pending=[kit]
    while pending:
        directory=pending.pop()
        normal(directory,'folder')
        for f in directory.iterdir():
            if f.is_dir():
                normal(f,'folder')
                pending.append(f)
            else:
                key=f.relative_to(kit).as_posix()
                check(key in expected,'Unexpected file in the QEMU folder.')
                states[f]=check_file(f,expected.pop(key))
                update('Windows runtime',len(states),390)
    check(not expected,'A file is missing from the QEMU folder.')
    return states
def arguments(kit,disc,choice):
    edition,kind,ram,adapter,sound=choice
    check((edition in DISCS and kind in ('Secure','UEFI','BIOS')and ram in (3072,4096)
          and adapter in ('none','user,model=virtio-net-pci') and sound in ('dsound','none') and
          disc.name=='nu_OS_2.1-RC4_'+edition+'_amd64.iso')and not any(','in str(f)for f in (kit,disc)),
          'Check session options.')
    q=kit/'qemu'
    boot=kit/'firmware'
    options=[str(q/'qemu-system-x86_64.exe'),'-L',str(q/'share'),'-no-user-config','-name','nu_ OS 2.1 Linux']
    if kind=='Secure':
        options+=['-machine','q35,smm=on','-accel','tcg,thread=multi,tb-size=128','-cpu','max',
                  '-global','driver=cfi.pflash01,property=secure,value=on']
    else:options+=['-machine','q35','-accel','whpx','-cpu','Nehalem-v1']
    options+=['-smp','3','-m',str(ram),'-no-reboot','-display','gtk','-vga','none',
              '-device','VGA,xres=1280,yres=800,vgamem_mb=32',
              '-device','qemu-xhci','-device','usb-tablet','-nic',adapter,'-monitor','none',
              '-serial','none','-rtc','base=utc',
              '-audiodev',sound+',in.voices=0,id=player','-device','ich9-intel-hda',
              '-device','hda-output,audiodev=player']
    if kind!='BIOS':
        firmware=boot/('OVMF_CODE_4M.secboot.fd'if kind=='Secure'else 'OVMF_CODE_4M.fd')
        initial=boot/('OVMF_VARS_4M.ms.fd'if kind=='Secure'else 'OVMF_VARS_4M.fd')
        options+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file='+firmware.as_posix(),
                  '-drive','if=pflash,unit=1,format=raw,snapshot=on,file='+initial.as_posix()]
    options+=['-drive','file='+disc.as_posix()+',format=raw,media=cdrom,if=ide,index=2,readonly=on,id=livecd',
              '-boot','order=d']
    return options
def review(folder,choice,update):
    kit,book=locations(folder)
    disc=folder/'Linux/Images'/('nu_OS_2.1-RC4_'+choice[0]+'_amd64.iso')
    args=arguments(kit,disc,choice)
    states=catalogue(kit,book,update)
    size,pin=DISCS[choice[0]]
    states[disc]=check_file(disc,pin,size,lambda i,n:update('Disc image',i,n))
    check(all(stamp(f)==s for f,s in states.items()),'Release files changed during the check.')
    return args
class Memory(ctypes.Structure):
    _fields_=[('size',ctypes.c_uint32),('load',ctypes.c_uint32)]+[(s,ctypes.c_uint64)
            for s in ('physical','ram','commit','free','virtual','unused','extended')]
def available():
    state=Memory()
    state.size=ctypes.sizeof(state)
    check(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state))),'Cannot read available memory.')
    return state.ram//M,state.free//M
def enough(ram,state):
    physical,commit=state
    return physical>=ram+2048 and commit>=ram+4608
def launch(release,choice,update,boot):
    check(boot is True or boot is False,'Choose one mode.')
    args=review(release,choice,update)
    if not boot:return
    check(enough(choice[2],available()),'Windows needs more memory. Close unused apps and choose 3 GB.')
    # An explicit click on Start is the only graphical launch path.
    directory=Path(args[0]).parent
    environment=dict(os.environ)
    for k in ('GCONV_PATH','GTK_PATH','GTK_MODULES','GIO_EXTRA_MODULES','GDK_PIXBUF_MODULE_FILE',
              'GTK_IM_MODULE_FILE','QEMU_MODULE_DIR','QEMU_FIRMWAREPATH','LD_PRELOAD'):
        environment.pop(k,None)
    environment['PATH']=str(directory)+os.pathsep+str(Path(os.environ['SystemRoot'])/'System32')
    environment['SDL_AUDIODRIVER']='dummy'
    handle=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                  shell=False,cwd=directory,env=environment,creationflags=subprocess.CREATE_NO_WINDOW)
    update('Running',0,1)
    check(handle.wait()==0,'The VM closed unexpectedly. For fast modes check Windows Hypervisor Platform.')
def main():
    parser=argparse.ArgumentParser(description='Verify a live session, or open the nu_ Linux window.')
    parser.add_argument('--check',action='store_true',help='Only verify the chosen disc and its Windows kit.')
    parser.add_argument('--edition',choices=tuple(DISCS),default='Open')
    parser.add_argument('--firmware',choices=('Secure','UEFI','BIOS'),default='Secure')
    parser.add_argument('--large',action='store_true')
    parser.add_argument('--mute',action='store_true',help='Start with silent guest playback.')
    parser.add_argument('--internet',action='store_true')
    args=parser.parse_args()
    choice=profile(args.edition,args.firmware,not args.large,args.internet,args.mute)
    release=PROJECT.parent
    if args.check:
        previous=[]
        def progress(name,pos,size):
            current=(name,pos*10//size)
            if previous!=[current]:
                print(name,str(current[1]*10)+'%',flush=True)
                previous[:]=[current]
        launch(release,choice,progress,False)
        print('Verified 390 runtime files and',choice[0],DISCS[choice[0]][1])
    else:
        import session_window
        session_window.open_panel(release,choice,sys.modules[__name__])
if __name__=='__main__':main()
