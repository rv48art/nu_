"""Verify the Pi partition contents and program packages directly from the card."""
from pathlib import Path
import os,json,hashlib,sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import expand
from vendor import vm,check,valid,home,hashfile
import debian_lab as lab,nu_language as nu,pi_finish,press
from card import Card
lts=vm.PROJECT/'pi-system/lts'
volt=vm.PROJECT/'pi-system/volt'
def info(disk):
    base=expand.base()
    root,book=lab.packages()
    stamp,file=press.signed_daily()
    facts=json.loads(stamp.read_bytes())
    daily=dict(bytes=facts['bytes'],name='daily.cvd',engine=facts['engine'],version=facts['daily'],
               sha256=facts['sha256'],published=facts['published_epoch'],verified=True,online_check=facts['engine_online'])
    check(daily['version']==28226 and daily['engine']=='1.4.7','Engine and definitions')
    check(disk.stat().st_nlink==1 and disk.resolve()==disk and disk.stat().st_size==base['img_bytes'],'Staged card')
    details=pi_finish.evidence(disk)
    check(details['firmware_partition_sha256']==base['firmware_partition_sha256'] and
          details['boot_files']==base['boot_files'],'Both device trees, firmware and kernels')
    c=Card(disk)
    try:
        version=json.loads(c.file('/usr/share/nu-pi/release.json'))
        expected=lab.deb.version
        import security_debs
        status=c.file('/var/lib/dpkg/status').decode()
        check(version['version']==expected and expected in status,'Installed package')
        details.update(security=security_debs.installed(status),security_index=security_debs.PIN)
        for k in ('Boot.nu','Timer.nu'):
            b=c.file('/usr/share/nu-pi/'+k)
            check(b==((here if k=='Boot.nu' else lts)/k).read_bytes(),'Installed settings '+k)
            text=b.decode('utf8')
            lines=nu.execute(nu.compile_text(text))
            check(lines==nu.execute(nu.compile_text(nu.notation(text))),'Glyphs '+k)
            if k=='Boot.nu':check(lines[0]==version['edition'] and lines[4:]==version['required'],'Edition entry')
            else:check(lines==c.file('/etc/systemd/system-preset/00-nu-guard.preset').decode().splitlines()==
                      ['enable nu-guard-engine.timer'],'Timer preset')
        check('nu-guard-engine.timer' in c.children(c.locate('/etc/systemd/system/timers.target.wants')),'Installer timer registration')
        for k in ('nu-guard-engine.timer','nu-guard-engine.service'):
            template=lts/k
            check(c.file('/usr/lib/systemd/system/'+k)==template.read_bytes(),'Service verification')
        for f in ('Select.nu','guard_lts.py','capsule.py','refresh.py'):
            check(c.file('/usr/lib/nu-os/guard-lts/'+f)==(lts/f).read_bytes(),'Runtime '+f)
        check(c.file('/usr/bin/nu-guard')==(lts/'nu-guard').read_bytes(),'Scanner frontend')
        def read(name):return c.file('/usr/lib/nu-os/guard-lts/seed/'+name)
        source=read('engine.json')
        check(hashlib.sha256(source).hexdigest()==base['engine_manifest'],'Active scanner')
        for k,h in json.loads(source)['contents'].items():
            check(hashlib.sha256(read(k)).hexdigest()==h,'Installed file '+k)
        cvd=c.file('/var/lib/clamav/daily.cvd')
        check(hashlib.sha256(cvd).hexdigest()==daily['sha256'],'Signed daily definitions on card')
        catalog=c.file('/usr/lib/nu-os/volt/Volt.json')
        check(hashlib.sha256(catalog).hexdigest()=='e7297cde1539f7e3267fd010e0824eb2cd34f14144e959c23b3d20e6d3020b07','Volt catalogue')
        for k,r in json.loads(catalog).items():
            for ext,field in (('.pck','sha256'),('.svg','icon')):
                check(hashlib.sha256(c.file('/usr/lib/nu-os/volt/'+k+ext)).hexdigest()==r[field],'Installed '+k+ext)
        program=c.file('/usr/lib/nu-os/volt/yolk-volt')
        check(program==c.file('/usr/lib/nu-os/volt/yolk-volt-1bit'),'Both native launch names')
        check(hashlib.sha256(program).hexdigest()=='db7d7d06119746bfc039cf647f54cf751326271d172c1a9c668e74eaac99d15b','Installed Linux ARM64 player')
        for key in ('launch.py','Play.nu','Volt.nu'):
            check(c.file('/usr/lib/nu-os/volt/'+key)==(volt/key).read_bytes(),'Installed launcher '+key)
        for key in ('game_panel.py','game_core.py'):
            check(c.file('/usr/lib/nu-os/studio/'+key)==(volt/key).read_bytes(),'Installed game library '+key)
        check('yolk' not in c.children(c.locate('/usr/lib/nu-os/studio/Games')),'Retired edition')
        check(c.file('/usr/lib/nu-os/studio/Assistant/GameNames.nu')==(volt/'GameNames.nu').read_bytes(),'Assistant policy')
        details.update(games={k:dict(version=r['version'],sha256=r['sha256'],assets=r['entries']) for k,r in json.loads(catalog).items()})
        details.update(daily=daily,version=version,engine=base['engine'],engine_manifest=base['engine_manifest'],update_timer=True)
        check('2.1 RC4' in details['os_release'] and version['edition']=='nu_ OS 2.1 RC4 / Raspberry Pi','Release')
        check(c.file('/usr/share/nu-pi/Boot.nu')==(here/'Boot.nu').read_bytes() and
              nu.notation((here/'Boot.nu').read_text('utf8'))==(here/'Boot.nus').read_text('utf8'),'Shipped symbols')
        check(set(details['games'])==set(base['games']) and details['games']==base['games'],'Original games')
        package=book['packages']['arm64']
        details.update(package={k:package[k] for k in ('bytes','name','sha256')},source_disk=base['img_sha256'],
                        source_image=base['sha256'],desktop=expected,first_setup=base['first_setup'],
                        hardware_tested=False,software_profile='nu-pi-rc4-1')
        return details
    finally:c.close()
