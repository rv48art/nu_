#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8
cd /run/nu
test "$(dpkg --print-architecture)" = arm64
test -x /usr/bin/nu_ && test -x /usr/bin/nu-start
test -e /usr/lib/raspberrypi-sys-mods/imager_custom
test -d /usr/lib/modules/6.18.65+rpt-rpi-2712
test -d /usr/lib/modules/6.18.65+rpt-rpi-v8
grep -q lxsession-xdg-autostart /etc/xdg/labwc/autostart
test -z "$(dpkg --audit)"
test -z "$(dpkg -V nu-os-desktop nu-auku-data)"
test -z "$(find /etc/ssh -maxdepth 1 -name 'ssh_host_*_key' -print)"
test "$(cat /etc/machine-id)" = uninitialized
test -x /usr/bin/unattended-upgrade
test -x /usr/bin/freshclam
test -x /usr/bin/firefox
test -x /usr/bin/wg
test -d /etc/xdg/autostart
for f in /var/lib/clamav/{main,bytecode,daily}.cvd; do sigtool --info "$f" | grep 'Verification OK';done
nu_ reference Boot.nu >pi.values
nu_ reference Services.nu >services.values
python3 -IB - <<'PY'
from pathlib import Path
import os,json,hashlib
values=Path('pi.values').read_text('utf8').splitlines()
assert len(values)==12 and values[1]=='nu_ OS'
d=Path('/usr/share/nu-pi')
assert not d.is_symlink()
d.mkdir(exist_ok=True,mode=0o755)
def create(p,b,mode=0o644,older=None):
    if isinstance(b,str):b=b.encode('utf8')
    p=Path(p)
    assert not p.is_symlink() and p.resolve()==p
    if not p.exists():
        with p.open('xb') as f:f.write(b)
    if older and p.read_bytes()!=b:
        assert hashlib.sha256(p.read_bytes()).hexdigest()==older
        staged=p.with_name('.'+p.name+'.new')
        assert not staged.is_symlink() and staged.resolve()==staged
        with staged.open('xb') as f:f.write(b)
        staged.chmod(mode)
        staged.replace(p)
    assert p.read_bytes()==b,p
    p.chmod(mode)
# Keep explicit system service choices when systemd applies its first boot
# presets. No SSH flag or login credentials are included in the image.
profile=Path('/etc/systemd/system-preset')
assert not profile.is_symlink() and profile.resolve()==profile
profile.mkdir(exist_ok=True,mode=0o755)
service_lines=Path('services.values').read_text('utf8').splitlines()
assert len(service_lines)==16 and len(set(service_lines))==len(service_lines)
assert service_lines[-1]=='ignore *' and all(v.startswith(('enable ','disable ')) for v in service_lines[:-1])
assert {'disable ssh.service','disable ssh.socket','disable wayvnc.service','disable rpcbind.socket',
    'enable apt-daily.timer','enable apt-daily-upgrade.timer','enable clamav-freshclam.service',
    'disable clamav-freshclam-once.service','disable clamav-freshclam-once.timer',
    'enable unattended-upgrades.service'}<=set(service_lines)
create(d/'Services.nu',Path('Services.nu').read_bytes(),older='4f3f7d78ee5bba72537068a496b47afc15acc3aca3d36fa4cdd4d9d8d13412f7')
create(profile/'00-nu-pi.preset','\n'.join(service_lines)+'\n',older='c84d059d60a71462e13976884c41b43dfe4337d4ab1a885c2cd248bbf68c037b')
updates=Path('/etc/systemd/system/clamav-freshclam.service.d')
assert not updates.is_symlink() and updates.resolve()==updates
updates.mkdir(exist_ok=True,mode=0o755)
create(updates/'nu-retry.conf','[Service]\nRestart=on-failure\nRestartSec=1800\n')
create(d/'Boot.nu',Path('Boot.nu').read_bytes())
create(d/'release.json',json.dumps(dict(edition=values[0],base=values[3],required=values[4:],arch='arm64',version='2.1~rc1-1'),indent=2)+'\n')
# Provide a local variant name while retaining Debian identity and update channels.
stock=Path('/usr/lib/os-release').read_text('utf8').splitlines()
assert {'ID=debian','VERSION_ID="13"'}<=set(stock)
line='PRETTY_NAME="'+values[0]+' (Debian 13)"'
data='\n'.join([line]+[s for s in stock if not s.startswith(('PRETTY_NAME=','VARIANT=','VARIANT_ID='))]+['VARIANT="nu_ OS Raspberry Pi"','VARIANT_ID=nu-pi'])+'\n'
etc=Path('/etc/os-release')
if etc.is_symlink():
    assert etc.resolve()==Path('/usr/lib/os-release')
    temp=Path('/etc/.nu-os-release')
    create(temp,data)
    temp.replace(etc)
elif etc.is_file() and etc.read_bytes()==Path('/usr/lib/os-release').read_bytes():
    temp=Path('/etc/.nu-os-release')
    create(temp,data)
    temp.replace(etc)
else:create(etc,data)
assert etc.read_text()==data
create('/usr/share/nu-pi/start',Path('start-pi').read_bytes(),0o755)
create('/etc/xdg/autostart/nu-workspace.desktop','''[Desktop Entry]
Type=Application
Name=nu_ Workspace
Comment=Open the local workspace after your Raspberry Pi desktop starts
TryExec=/usr/bin/nu-start
Exec=/usr/share/nu-pi/start
Icon=nu-os
Terminal=false
StartupNotify=false
''')
create('/etc/apt/apt.conf.d/52nu-pi-security','''// Use the signed origins selected by Debian unattended-upgrades.
APT::Periodic::Enable "1";
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
Unattended-Upgrade::Automatic-Reboot "false";
''')
PY
for unit in apt-daily.timer apt-daily-upgrade.timer clamav-freshclam.service;do
    if ! systemctl --root=/ is-enabled --quiet "$unit";then systemctl --root=/ enable "$unit";fi
    systemctl --root=/ is-enabled "$unit" |grep -Fx enabled
done
for unit in ssh.service ssh.socket rpcbind.socket rpcbind.service wayvnc.service clamav-freshclam-once.service clamav-freshclam-once.timer;do
    if systemctl --root=/ is-enabled --quiet "$unit";then systemctl --root=/ disable "$unit";fi
    if systemctl --root=/ is-enabled --quiet "$unit";then echo "Unexpected startup unit $unit";exit 2;fi
done
test -L /etc/systemd/system/multi-user.target.wants/NetworkManager.service
test -L /etc/systemd/system/multi-user.target.wants/sshswitch.service
test -L /etc/systemd/system/multi-user.target.wants/unattended-upgrades.service
echo NU-PI-SERVICE-SELECTION
apt-config dump >/tmp/nu-apt-config
grep -E '^APT::Periodic::(Enable|Update-Package-Lists|Unattended-Upgrade) ' /tmp/nu-apt-config
grep -F 'Unattended-Upgrade::Automatic-Reboot "false";' /tmp/nu-apt-config
grep 'Unattended-Upgrade::Origins-Pattern' /tmp/nu-apt-config |grep 'Debian-Security'
grep -E '^(Checks|DatabaseMirror|DatabaseDirectory|DatabaseOwner|Bytecode|TestDatabases) ' /etc/clamav/freshclam.conf
dpkg-query -W firefox wireguard-tools clamav clamav-freshclam unattended-upgrades nu-os-desktop nu-auku-data
test ! -e /usr/sbin/policy-rc.d
test -f /etc/xdg/autostart/piwiz.desktop
test "$(stat -c '%u:%a' /etc/xdg/autostart/nu-workspace.desktop)" = 0:644
test "$(stat -c '%u:%a' /usr/share/nu-pi/start)" = 0:755
grep -F 'rpi-first-boot-wizard' /etc/lightdm/lightdm.conf
grep -F 'PRETTY_NAME=' /etc/os-release
echo NU-PI-PROFILE-PASS
