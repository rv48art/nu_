"""Independent observations for nu-verify. Local files are not an external root of trust."""
from pathlib import Path
import hashlib
import json
import os
import re
import stat
import subprocess


def manifest(path=Path('/usr/share/nu-os/manifest.json')):
    def owned(p):
        s=p.lstat()
        if not stat.S_ISREG(s.st_mode) or s.st_mode & 0o022 or s.st_uid or s.st_gid:
            raise ValueError(f'Unexpected ownership or type at {p}')
        return s
    owned(path)
    rows=json.loads(path.read_text('utf8'))
    needed={'/usr/lib/nu-os/studio/desktop.py','/usr/lib/nu-os/sdk/native','/usr/local/bin/nu_',
            '/etc/nftables.conf','/usr/share/nu-os/firewall.json','/etc/sudoers.d/70-nu-session'}
    if not needed<=rows.keys() or len(rows)<650:
        return False,'Incomplete project record'
    for name,e in rows.items():
        p=Path(name)
        if not name.startswith(('/usr/','/etc/')) or p.resolve()!=p:
            return False,'Unexpected path in project record'
        s=owned(p)
        if s.st_size!=e['size'] or stat.S_IMODE(s.st_mode)!=e['mode']:
            return False,f'Changed size or mode at {p}'
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=e['sha256']:
                return False,f'Content changed at {p}'
    for name in ('/usr/lib/nu-os','/usr/local/bin'):
        folder=Path(name)
        for file in folder.rglob('*'):
            if name=='/usr/local/bin' and not file.name.startswith('nu'):continue
            if file.is_symlink():return False,'Unexpected link at '+str(file)
            if file.is_file() and str(file) not in rows:
                return False,'Unlisted file '+str(file)
    return True,f'{len(rows)} hashes, modes and owners match'


def clean_nft(obj):
    if isinstance(obj,dict):
        return {k:clean_nft(v) for k,v in obj.items() if k not in ('handle','index','packets','bytes')}
    if isinstance(obj,list):return [clean_nft(i) for i in obj]
    return obj


def table(obj):
    rows=[clean_nft(v) for v in obj['nftables'] if 'metainfo' not in v]
    if not rows or not any('rule' in a for a in rows):raise ValueError('Incomplete firewall')
    return rows


def firewall(call):
    current=json.loads(call('nft','-js','list','table','inet','nu_filter'))
    original=json.loads(Path('/usr/share/nu-os/firewall.json').read_text('utf8'))
    ok=table(current)==table(original)
    return ok,'matches the build rules' if ok else 'active rules differ from the build'


def homes():
    import pwd
    members=[u for u in pwd.getpwall() if 1000<=u.pw_uid<60000 and u.pw_dir.startswith('/home/')]
    if not members:return False,'No installed local user found'
    for u in members:
        q=Path(u.pw_dir)
        s=q.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid!=u.pw_uid or stat.S_IMODE(s.st_mode)!=0o700:
            return False,'Review local home access'
    return True,('1 private home' if len(members)==1 else f'{len(members)} private homes')


def listeners(data):
    open_ports=[]
    for row in data.splitlines():
        bits=row.split()
        if len(bits)<4:raise ValueError('Unrecognised local socket report')
        local=bits[3]
        host=local.rsplit(':',1)[0].strip('[]')
        if not (host.startswith('127.') or host=='::1'):
            open_ports.append(local)
    return not open_ports,'no public TCP listeners' if not open_ports else 'review '+', '.join(open_ports[:4])


def update_policy(text):
    expected={'APT::Get::AllowUnauthenticated':'false',
              'Acquire::AllowInsecureRepositories':'false',
              'Acquire::AllowDowngradeToInsecureRepositories':'false',
              'Acquire::Check-Date':'true','Acquire::Check-Valid-Until':'true',
              'Acquire::https::Verify-Peer':'true','Acquire::https::Verify-Host':'true',
              'APT::Periodic::Unattended-Upgrade':'1','APT::Periodic::Update-Package-Lists':'1',
              'APT::Update::Error-Mode':'any'}
    options={k.casefold():v for k,v in re.findall(r'(?m)^([a-zA-Z0-9:-]+) "([^"]*)";$',text)}
    bad=[k for k,v in expected.items() if options.get(k.casefold())!=v]
    origins=re.findall(r'(?im)^Unattended-Upgrade::(?:Origins-Pattern|Allowed-Origins):: "([^"]+)";$',text)
    ok=origins==['origin=Debian,codename=trixie-security,label=Debian-Security']
    if not ok:bad.append('unattended origins')
    return not bad,'authenticated sources, Debian Security' if not bad else ', '.join(bad)


def installed_policy():
    options=Path('/etc/lightdm/lightdm.conf.d/60-nu.conf').read_text('utf8').splitlines()
    visible=set(line.strip() for line in options)
    allowed={'allow-guest=false','xserver-allow-tcp=false','greeter-hide-users=true'}
    enabled=[]
    for p in (Path('/etc/lightdm/lightdm.conf'),*Path('/etc/lightdm/lightdm.conf.d').glob('*.conf')):
        if p.is_file() and re.search(r'(?m)^\s*autologin-user\s*=\s*\S',p.read_text('utf8')):
            enabled.append(p.name)
    ok=allowed<=visible and not enabled
    return ok,'manual login, no guest' if ok else 'review automatic login and guest settings'


def checks(test,match,call,live,strict):
    test('Project files',manifest)
    test('Full firewall table',lambda:firewall(call))
    test('Update policy',lambda:update_policy(call('apt-config','dump')))
    test('Sudo configuration',lambda:(call('visudo','-cq')=='','syntax checked'))
    test('External TCP listeners',lambda:listeners(call('ss','-H','-ltn')))
    if not live:
        test('Home permissions',homes)
        test('Login restrictions',installed_policy)
    if strict:
        import protection
        test('Persistent session',lambda:(not live,'a permanent installation is required' if live else 'installed'))
        try:
            note,rows=protection.probe()
            for name,ok,detail in rows:
                test('Strict '+name,lambda a=ok,d=detail:(a,d))
        except (OSError,ValueError,TypeError,KeyError,RuntimeError,IndexError,subprocess.SubprocessError) as err:
            test('Strict security observations',lambda:(False,str(err)))
        def pending():
            text=call('apt-get','-s','upgrade',timeout=90)
            clean='0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.' in text.splitlines()
            return clean,'no pending APT upgrades' if clean else 'review available upgrades'
        test('Pending upgrades',pending)
        def kernel():
            boot=Path('/vmlinuz')
            return boot.is_symlink() and boot.resolve().name=='vmlinuz-'+os.uname().release,'running kernel matches /vmlinuz'
        test('Kernel in use',kernel)
