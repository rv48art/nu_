"""Read-only, local checks for a nu_ OS installation."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import system_info
import recipes

ROOT = Path('/usr/lib/nu-os')
SDK = ROOT / 'sdk'
PROGRAM = ROOT / 'studio/Programs/Signal.nu'
os.environ.update(PATH='/usr/local/sbin:/usr/sbin:/usr/local/bin:/usr/bin:/bin', LC_ALL='C.UTF-8')
APPS = """xfce4-terminal thunar firefox-esr libreoffice vlc gnome-calculator keepassxc mousepad
xfce4-appfinder xfce4-settings-manager nm-connection-editor xfce4-display-settings pavucontrol
gnome-disks xfce4-taskmanager timeshift-launcher xfce4-session-logout synaptic-pkexec
exo-open nu_ nu-guard nu-check nu-update cc make git curl python3 shellcheck vim nano btop htop rg rsync
bwrap prlimit wg openssl""".split()


def call(*args,timeout=10):
    out=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,stdin=subprocess.DEVNULL,
                       text=True,errors='replace')
    if out.returncode:
        raise RuntimeError(f'{args[0]} returned {out.returncode}')
    return out.stdout.strip()


def hash_count():
    count=0
    for line in (SDK/'SHA256SUMS').read_text().splitlines():
        digest, relative=line.split('  ',1)
        p=SDK/relative
        if not p.resolve().is_relative_to(SDK):
            raise ValueError('Non-local file')
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
                raise ValueError(f'Changed file {relative}')
        count+=1
    if count<500:raise ValueError('Incomplete SDK manifest')
    return count


def program_check():
    data=json.loads(Path('/usr/share/nu-os/nu-trace.json').read_text())
    programs={p+'.nu':hashlib.sha256(recipes.source(p).encode()).hexdigest() for p in recipes.PROGRAMS}
    if {t['program'] for t in data}!=set(programs):
        return False,'program list differs from the original build'
    ok=all(t.get('native_matches_reference') is True and t['source_sha256']==programs[t['program']] for t in data)
    return ok,f'{len(programs)} nu_ programs, {len(data)} build evaluations'


def policy_files():
    wanted={'/etc/nftables.conf':recipes.run('Firewall'),
            '/etc/sysctl.d/70-nu-desktop.conf':recipes.run('Kernel'),
            '/etc/nu-guard/clamd.conf':recipes.run('Antivirus',mode='scanner'),
            '/etc/nu-guard/freshclam.conf':recipes.run('Antivirus',mode='update')}
    bad=[k for k,v in wanted.items() if Path(k).read_text().splitlines()!=v]
    return not bad,', '.join(bad) if bad else 'matches Firewall.nu, Kernel.nu and Antivirus.nu'


def policies():
    data=json.loads(call('nft','--json','list','table','inet','nu_filter'))
    chains=[x['chain'] for x in data['nftables'] if 'chain' in x]
    policies={x.get('hook'):x.get('policy') for x in chains}
    return all(policies.get(k)=='drop' for k in ('input','forward'))


def verify(strict=False):
    results=[]
    def test(name,function):
        try:
            ok,detail=function()
            results.append((name,bool(ok),str(detail)))
        except (OSError,ValueError,TypeError,RuntimeError,subprocess.SubprocessError,IndexError,KeyError) as e:
            results.append((name,False,str(e)))
    def match(name,expected,*args):
        def check():
            observed=call(*args)
            return observed==expected,observed or 'clean'
        test(name,check)
    def programs():
        tools=APPS+(['calamares-install-debian'] if system_info.LIVE else [])
        missing=[x for x in tools if not shutil.which(x)]
        return not missing,', '.join(missing) if missing else f'{len(tools)} commands found'
    def symbols():
        entries=json.loads((SDK/'symbols/catalog.json').read_text())
        ok=(len({e['id'] for e in entries})==59 and len({e['name'] for e in entries})==len(entries)==84 and
            len({e['file'] for e in entries})==84 and all(e['codepoint']==f"U+{0xE000+e['id']:04X}" for e in entries) and
            all((SDK/'symbols'/e['file']).is_file() for e in entries))
        fonts=SDK/'fonts'
        ok=ok and all((fonts/(name+'.ttf')).is_file() for name in ('NuSymbols','NuGeometry'))
        return ok,f"{len(entries)} symbols / {len({e['id'] for e in entries})} operations / 2 fonts"
    def sources():
        source=Path('/etc/apt/sources.list').read_text()
        expected=Path('/usr/share/nu-os/sources.list').read_text()
        signed='signed-by=/usr/share/keyrings/debian-archive-keyring.gpg'
        ok=source==expected and source.count(signed)==3 and 'trixie-security' in source
        ok=ok and not Path('/etc/apt/sources.list.d/debian-live-media.list').exists()
        return ok,'release, point updates and security' if ok else 'differs from shipped configuration'
    test('OS source',program_check)
    test('Policy files',policy_files)
    test('Applications',programs)
    test('Symbols',symbols)
    test('SDK files',lambda:(True,f'{hash_count()} hashes match'))
    match('Package state','','dpkg','--audit')
    for target,file in [('limits','/etc/security/limits.d/70-nu-core.conf'),
                        ('apt','/etc/apt/apt.conf.d/90nu-trust'),
                        ('sudo','/etc/sudoers.d/70-nu-session')]:
        if target!='sudo' or not os.getuid():
            test('Privacy.nu / '+target,lambda path=file,t=target:(
                Path(path).read_text('utf8').splitlines()==recipes.run('Privacy',target=t),path))
    def boot_flags():
        flags=set(Path('/proc/cmdline').read_text('utf8').split())
        wanted={'init_on_alloc=1','init_on_free=1','slab_nomerge','page_alloc.shuffle=1','randomize_kstack_offset=on'}
        missing=wanted-flags
        return not missing,'memory options present' if not missing else 'missing '+', '.join(sorted(missing))
    test('Boot parameters',boot_flags)
    test('Debian sources',sources)
    if os.getuid()==0:
        def permissions():
            files=call('find','/etc','/usr/lib/nu-os','/usr/local','-xdev',
                       '(', '-type','f','-o','-type','d',')','-perm','-0002','-print','-quit')
            return not files,files or 'no world-writable configuration or tools'
        test('Configuration permissions',permissions)
        if system_info.secure_boot()=='On':
            test('Kernel lockdown',lambda:(any(x in Path('/sys/kernel/security/lockdown').read_text()
                 for x in ('[integrity]','[confidentiality]')),'Secure Boot requires an active lockdown mode'))
    for service in ('nftables','apparmor'):
        match(service,'active','systemctl','is-active',service+'.service')
    def antivirus():
        data=json.loads(call('/usr/local/bin/nu-guard','--json',timeout=24))
        ok=all(data[key] is True for key in ('running','watching','automatic'))
        ok=ok and data['active_database']==data['daily'] and data['daily']>0
        detail=f"ClamAV {data['loaded']} / {data['active_database']}, monitoring and timers active" if ok else data['info']
        return ok,detail
    test('Antivirus protection',antivirus)
    if os.getuid()==0:
        test('Antivirus engine files',lambda:(
           call('/usr/bin/python3','-IB',ROOT/'guard/engine.py','--check',timeout=25)=='','local file hashes and ownership'))
    match('Security updates','enabled','systemctl','is-enabled','apt-daily-upgrade.timer')
    for setting,expected in [('kernel.kptr_restrict','2'),('kernel.dmesg_restrict','1'),
                             ('kernel.randomize_va_space','2'),('kernel.yama.ptrace_scope','1'),
                             ('kernel.unprivileged_bpf_disabled','2')]:
        match(setting,expected,'sysctl','-n',setting)
    if os.getuid()==0:
        import checks
        checks.checks(test,match,call,system_info.LIVE,strict)
        for key in ('kernel.sysrq','kernel.kexec_load_disabled','net.core.bpf_jit_harden',
                    'net.ipv4.conf.all.rp_filter','net.ipv4.conf.default.rp_filter','net.ipv4.tcp_rfc1337',
                    'net.ipv4.ip_forward','net.ipv6.conf.all.forwarding','fs.protected_regular',
                    'fs.protected_fifos','fs.suid_dumpable','fs.protected_hardlinks','fs.protected_symlinks',
                    'kernel.perf_event_paranoid'):
            rules=dict(line.split(' = ',1) for line in recipes.run('Kernel') if ' = ' in line)
            match(key,rules[key],'sysctl','-n',key)
        test('Firewall policy',lambda:(policies(),'input and forwarding must drop by default'))
        def profiles():
            n=int(call('aa-status','--enforced'))
            return n>0,f'{n} enforcing'
        test('AppArmor profiles',profiles)
        test('Root password',lambda:(call('passwd','-S','root').split()[1]=='L','must be locked'))
        if not system_info.LIVE and Path('/var/lib/nu-os/fallback-installed').exists():
            efi=Path('/boot/efi/EFI')
            test('UEFI fallback',lambda:((efi/'debian/shimx64.efi').read_bytes()==(efi/'BOOT/BOOTX64.EFI').read_bytes()
                 and (efi/'BOOT/grubx64.efi').read_bytes()==(efi/'debian/grubx64.efi').read_bytes(), 'fallback must match installed shim and GRUB'))
        match('Failed units','','systemctl','--failed','--no-legend','--no-pager','--plain')
    else:
        def signal(engine):
            values=call('nu_',engine,str(PROGRAM)).splitlines()
            return [float(v) for v in values]==[49,8],', '.join(values)
        import worker
        test('Worker isolation',worker.check)
        test('Native worker',lambda:signal('run'))
        test('Reference VM',lambda:signal('reference'))
        def plan():
            edition=system_info.read(system_info.RELEASE)
            observed=call('nu_','system','Build','--arg','edition='+edition).splitlines()
            expected=list(map(str,recipes.run('Build',edition=edition)))
            return observed==expected and 'audit '+edition in observed,edition+' build preview'
        test('OS program in sandbox',plan)
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json',action='store_true')
    parser.add_argument('--strict',action='store_true',help='require a protected installed profile, encrypted disk and current signed repositories')
    ns=parser.parse_args()
    if ns.strict and os.getuid():
        parser.error('Administrator checks require sudo nu-verify --strict')
    checks=verify(ns.strict)
    summary=system_info.snapshot()
    if ns.json:
        print(json.dumps({'system':summary,'checks':[dict(name=k,passed=p,details=d) for k,p,d in checks]},indent=2))
    else:
        print(f"nu_ OS verification   /   {summary['Session']}   /   Secure Boot {summary['Secure Boot']}")
        for k,p,d in checks:
            print(f'{"PASS" if p else "FAIL"}   {k:<34} {d.replace(chr(10),", ")}')
        if os.getuid():print('For kernel policies and service checks, run sudo nu-verify.')
        else:print('Run nu-verify as your regular user to exercise the sandboxed runtime.')
        print(f'{sum(p for _,p,_ in checks)} of {len(checks)} checks passed')
    return int(any(not p for _,p,_ in checks))


if __name__=='__main__':
    sys.exit(main())
