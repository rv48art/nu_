#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -Eeuo pipefail
trap 'rc=$?; echo "NU-PI-ERROR at $LINENO result $rc"; exit "$rc"' ERR
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive
cd /run/nu
sha256sum --quiet -c Input.sha256
test "$(dpkg --print-architecture)" = arm64
test "$(cat /etc/machine-id)" = uninitialized
test ! -e /run/systemd/system
test "$(dpkg-query -W -f='${Version}' nu-os-desktop)" = '2.1~rc1-1'
test "$(dpkg-query -W -f='${Version}' nu-auku-data)" = '2.1~rc1-1'
test ! -e /usr/lib/nu-os/guard-lts
cmp /usr/share/nu-pi/Boot.nu Prior.nu
test ! -e /etc/systemd/system-preset/00-nu-guard.preset
nu_ reference Boot.nu > /run/nu/values.txt
nu_ reference Timer.nu > /run/nu/timers.txt
python3 -IBS - <<'PY'
import os,json,sys
from pathlib import Path
assert os.uname().machine=='aarch64'
d=Path('/usr/share/nu-pi')
assert d.resolve()==d
values=Path('values.txt').read_text('utf8').splitlines()
timers=Path('timers.txt').read_text('utf8').splitlines()
assert len(values)==12 and values[0]=='nu_ OS 2.1 RC2 / Raspberry Pi' and timers==['enable nu-guard-engine.timer']
r=json.loads((d/'release.json').read_bytes())
prior=values[0].replace('RC2','RC1')
assert r==dict(edition=prior,base=values[3],required=values[4:],arch='arm64',version='2.1~rc1-1')
r['version']='2.1~rc2-1'
r['edition']=values[0]
release=Path('/etc/os-release')
desc=release.read_text('utf8')
assert desc.count(prior)==1
for f,t in [(d/'Boot.nu',Path('Boot.nu').read_text('utf8')),(d/'release.json',json.dumps(r,indent=2)+'\n'),
           (release,desc.replace(prior,values[0]))]:
    assert f.resolve()==f and f.is_file() and f.stat().st_nlink==1 and f.stat().st_uid==0
    f.write_text(t,encoding='utf8')
PY
install -m0644 Timer.nu /usr/share/nu-pi/Timer.nu
install -m0644 timers.txt /etc/systemd/system-preset/00-nu-guard.preset
dpkg -i ./nu-os-desktop_2.1~rc2-1_arm64.deb
# Recheck the new database with the installed ARM64 tools as a restricted user.
seed=/usr/lib/nu-os/guard-lts/seed
test -f /var/lib/clamav/daily.cvd && test ! -L /var/lib/clamav/daily.cvd
test ! -e /var/lib/clamav/daily.cld
printf '%s\n' '75718babef3ebdd2f7f31c4ac03a59a0e412147a4f6da26fd566d9fe1d72564a  /var/lib/clamav/daily.cvd' \
              '66e172eca2ff336bd92b899b56cf702ac96d6c80fa3563bbfd43bee8d67047d3  daily.cvd' | sha256sum --strict -c -
setpriv --reuid=nobody --regid=nogroup --clear-groups --no-new-privs \
  env -i HOME=/ LC_ALL=C.UTF-8 PATH=/usr/bin:/bin LD_LIBRARY_PATH="$seed/lib" "$seed/bin/sigtool" --info /run/nu/daily.cvd | tee /tmp/verified-db
grep -qF 'Verification OK' /tmp/verified-db
grep -qFx 'Version: 28224' /tmp/verified-db
install -m 0644 -o clamav -g clamav daily.cvd /var/lib/clamav/daily.cvd
cmp daily.cvd /var/lib/clamav/daily.cvd
echo NU-PI-SIGNED-DAILY 28224
apt-get check
nu_ verify
nu_ run /usr/lib/nu-os/studio/Programs/Signal.nu
test -z "$(dpkg --audit)"
test "$(cat /etc/machine-id)" = uninitialized
for item in nu-guard-engine.timer apt-daily.timer apt-daily-upgrade.timer clamav-freshclam.service;do
    test "$(systemctl --root=/ is-enabled "$item")" = enabled
done
for item in ssh.service ssh.socket wayvnc.service rpcbind.socket;do
    if systemctl --root=/ is-enabled "$item" >/dev/null 2>&1;then exit 2;fi
done
grep '^PRETTY_NAME=' /etc/os-release
echo NU-PI-GUARD-UPGRADE-PASS
