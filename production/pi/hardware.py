"""Private Pi trials for the verified RC4 sparse image. No physical SD access."""
from pathlib import Path
import gzip,hashlib,json,os,re,subprocess as sp,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import boot_target as current
from boot_target import lab,home,check
from expand import fresh_json
from card import Card

def clean(label):
    folder=home/'machines'/label
    log=home/'logs'/(label+'-console.txt')
    receipt=home/'out'/(label+'.json')
    for f in (folder,log,receipt,receipt.with_name(label+'-observed.json'),receipt.with_name(label+'-checked.json')):
        check(f.resolve()==f and f.is_relative_to(home) and not os.path.lexists(f),'New test name required')
    return folder,log,receipt

def profiles(kernel):
    check(kernel.w==home and kernel.bin==lab.machine.bin and kernel.tools==lab.machine.tools
        and kernel.src==lab.machine.src,'Working folder bindings')
    check(kernel.bin.drive=='D:'and kernel.bin.resolve()==kernel.bin,'Trusted private host tools')

def room(mem,*,sd=False):
    # Keep the fixed card on D. Only the growing virtual SD overlay may
    # use the separate temporary Linux folder when D is short of space.
    state=lab.vm.capacity.host_state()
    phys,commit,win,local,limit=state
    check(home.drive=='D:'and home.resolve()==home and
          Path(os.environ['TEMP']).resolve()==home.parent/'tmp' and
          Path(os.environ['TMP']).resolve()==home.parent/'tmp','Local trial scratch')
    print('Trial capacity MiB',state,flush=True)
    if sd:
        import card_room
        check(mem==2048 and local>=2460, 'Private virtual SD profile and working space')
        card_room.ready(mem,2000,capped=True)
        return
    check(phys>=mem+2320 and 0<commit<=limit and commit>=mem+max(5600,512+(limit+9)//10)
          and win>=4600 and local>=1880,'Free host capacity before testing')

def boot(label):
    import kernel_probe as kernel
    profiles(kernel)
    four=label.startswith('raspi4')
    disk=current.image(current.active)
    data=current.profile_data()
    folder,log,receipt=clean(label)
    room(2048 if four else 1024)
    if four:
        name,dtb,release,page='kernel8.img','bcm2711-rpi-4-b.dtb','6.18.65+rpt-rpi-v8',4096
    else:
        name,dtb,release,page='kernel_2712.img','bcm2712-rpi-5-b.dtb','6.18.65+rpt-rpi-2712',16384
    raw=Card(disk)
    try:
        boot=raw.boot(name)
        tree=raw.boot(dtb)
        for k,b in ((name,boot),(dtb,tree)):
            check(data['boot_files'][k]['sha256']==kernel.digest(b),'Installed boot payload '+k)
        image=gzip.decompress(boot)
        check(image[56:60]==b'ARM\x64' and ('Linux version '+release+' ').encode()in image,'Pi kernel')
        ram=kernel.boot_payload(raw,release,page,four,guard=True,updates=data['daily'])
    finally:raw.close()
    folder.mkdir()
    def write(k,payload):
        dest=folder/k
        with dest.open('xb') as f:f.write(payload)
        check(lab.hashfile(dest)==kernel.digest(payload),'Readback '+k)
    write('Image',image)
    write('init.cpio',ram)
    if four:
        write('board.dtb',tree)
        sp.run([kernel.bin/'qemu-img.exe','create','-q','-f','qcow2','-F','raw','-b',disk,'sd.qcow2','16G'],
               cwd=folder,check=True,creationflags=sp.CREATE_NO_WINDOW,timeout=60)
        args=['-machine','raspi4b','-accel','tcg,thread=multi','-dtb','board.dtb','-drive','if=sd,file=sd.qcow2,format=qcow2']
        console='console=ttyAMA0,115200 earlycon=pl011,mmio32,0xfe201000 keep_bootcon'
    else:
        args=['-machine','virt,gic-version=3','-cpu','max','-m','1024','-smp','2','-accel','tcg,thread=multi']
        console='console=ttyAMA0,115200 earlycon=pl011,0x9000000'
    args+=['-kernel','Image','-initrd','init.cpio','-append',console+' loglevel=6 panic=2 rdinit=/init']
    print(label,release,'ARM64',page,'bytes, Pi 4 SD controller' if four else 'bytes, generic virt machine',flush=True)
    room(2048 if four else 1024)
    text,took=kernel.execute_kernel(label,folder,args,900)
    steps=['NU-KERNEL-BEGIN Linux '+release+' aarch64','NU-KERNEL-PAGES '+str(page),'NU-KERNEL-NU-PASS',
           'NU-KERNEL-GUARD-PASS 1.4.7 28226','NU-KERNEL-UTC ','Verification OK','NU-KERNEL-EXIT pass']
    if four:steps.append('NU-KERNEL-CARD-PASS')
    check(all(k in text for k in steps) and not any(k in text for k in ('NU-KERNEL-EXIT fail','timestamp in the future','Kernel panic')),
           'Inspect exact kernel and scanner markers')
    base=current.unchanged()
    lines=[row[row.index('NU-KERNEL-'):].strip()for row in text.splitlines()if 'NU-KERNEL-'in row]
    fresh_json(receipt,dict(name=label,img_sha256=base,kernel=name,kernel_sha256=kernel.digest(boot),
              image_sha256=kernel.digest(image),device_tree=dtb if four else None,
              device_tree_sha256=kernel.digest(tree) if four else None,
              seconds=took,page_bytes=page,nu_output=[49,8],engine='1.4.7',daily=data['daily'],markers=lines,
              test_initrd_sha256=kernel.digest(ram),release=release,model='raspi4b' if four else 'virt',
              network=False,physical_board=False,firmware_boot=False,sd_overlay_mounted=four,
              production_init=False,console=lab.hashfile(log),arguments=args))

def sd(label,previous=None):
    import card_boot as board,observer,mapped_card
    for module in (board,observer,mapped_card):profiles(module)
    folder,log,receipt=clean(label)
    room(2048,sd=True)
    if previous:
        check(re.fullmatch('card4-[1-9][0-9]',previous)and previous!=label,'Confirmed expanded SD required')
        prior=home/'out'/(previous+'-checked.json')
        check(prior.resolve()==prior and prior.is_file()and prior.stat().st_size<=12288,'Prior check record')
        doc=json.loads(prior.read_bytes())
        check(doc['test']==previous and doc['growth'] and doc['profile']==current.active and
             doc['img_sha256']==current.current[2]['img_sha256'] and
             doc['results']==lab.hashfile(home/'out'/(previous+'.json')) and
             doc['overlay']==lab.hashfile(mapped_card.first_overlay(previous,current.active)),'Check the original overlay')
        board.run(label,current.active,previous,'observe')
    else:
        board.run(label,current.active,'timing')
    raw=json.loads(receipt.read_bytes())
    check(raw['pid1_is_systemd'] and raw['local_growth']==(not previous) and raw['reason']=='QEMU exited with code 0'
          and raw['scheduler']=='timing' and not raw['real_board'] and raw['previous_overlay']==previous and
          not raw['base_writes'] and raw['profile']==current.active and raw['test']==label,'Orderly virtual SD result')
    result=dict(test=label,profile=current.active,results=lab.hashfile(receipt),console=lab.hashfile(log),
          previous=previous,growth=not previous,overlay=lab.hashfile(folder/'sd.qcow2' if previous else mapped_card.first_overlay(label,current.active)),
          img_sha256=current.unchanged(),
          board=False,network=False)
    if previous:
        observed=home/'out'/(label+'-observed.json')
        info=json.loads(observed.read_bytes())
        check(all(info[k]for k in ('graphical_target','multi_user','manager_active','workspace_verified')),'Desktop evidence')
        result.update(observed=lab.hashfile(observed))
    else:
        check(raw['growth_check'] and raw['expanded_bytes']==16634609664,'Expected root expansion')
    fresh_json(home/'out'/(label+'-checked.json'),result)

def run(name,pin,label,*prior):
    check(re.fullmatch(r'(?:card4|virt5|raspi4)-[1-9][0-9]',label)and int(label.split('-')[1])>=14 and
          (not prior or len(prior)==1 and label.startswith('card4-')),'Test selection')
    current.bind(name,pin)
    if label.startswith('card4-'):sd(label,*prior)
    else:boot(label)

if __name__=='__main__':run(*sys.argv[1:])
