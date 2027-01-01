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
test "$(dpkg-query -W -f='${Version}' nu-os-desktop)" = '2.1~rc3-2'
test "$(dpkg-query -W -f='${Version}' nu-auku-data)" = '2.1~rc1-1'
test -d /usr/lib/nu-os/guard-lts
cmp /usr/share/nu-pi/Boot.nu Prior.nu
cmp Timer.nu /usr/share/nu-pi/Timer.nu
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
assert len(values)==12 and values[0]=='nu_ OS 2.1 RC4 / Raspberry Pi' and timers==['enable nu-guard-engine.timer']
r=json.loads((d/'release.json').read_bytes())
prior=values[0].replace('RC4','RC3')
assert r==dict(edition=prior,base=values[3],required=values[4:],arch='arm64',version='2.1~rc3-2')
r['version']='2.1~rc4-1'
r['edition']=values[0]
release=Path('/etc/os-release')
desc=release.read_text('utf8')
assert desc.count(prior)==1
for f,t in [(d/'Boot.nu',Path('Boot.nu').read_text('utf8')),(d/'release.json',json.dumps(r,indent=2)+'\n'),
           (release,desc.replace(prior,values[0]))]:
    assert f.resolve()==f and f.is_file() and f.stat().st_nlink==1 and f.stat().st_uid==0
    f.write_text(t,encoding='utf8')
PY
cmp timers.txt /etc/systemd/system-preset/00-nu-guard.preset
for part in mariadb-common libmariadb3; do
    test "$(dpkg-query -W -f='${Version}' "$part")" = '1:11.8.9+ds-0+deb13u1'
done
# Both packages are in the signed Debian security indexes reviewed by security_debs.py.
dpkg -i ./mariadb-common_11.8.10+ds-0+deb13u1_all.deb ./libmariadb3_11.8.10+ds-0+deb13u1_arm64.deb
for part in mariadb-common libmariadb3; do
    test "$(dpkg-query -W -f='${Status} ${Version}' "$part")" = 'install ok installed 1:11.8.10+ds-0+deb13u1'
done
echo NU-PI-SECURITY-PASS 1:11.8.10+ds-0+deb13u1
dpkg -i ./nu-os-desktop_2.1~rc4-1_arm64.deb
# Recheck the new database with the installed ARM64 tools as a restricted user.
seed=/usr/lib/nu-os/guard-lts/seed
test -f /var/lib/clamav/daily.cvd && test ! -L /var/lib/clamav/daily.cvd
test ! -e /var/lib/clamav/daily.cld
printf '%s\n' '66e172eca2ff336bd92b899b56cf702ac96d6c80fa3563bbfd43bee8d67047d3  /var/lib/clamav/daily.cvd' \
              '398f9379d0092ded2c897b599b0868c191309863caac9738d17dadf2b3edbda4  daily.cvd' | sha256sum --strict -c -
setpriv --reuid=nobody --regid=nogroup --clear-groups --no-new-privs \
  env -i HOME=/ LC_ALL=C.UTF-8 PATH=/usr/bin:/bin LD_LIBRARY_PATH="$seed/lib" "$seed/bin/sigtool" --info /run/nu/daily.cvd | tee /tmp/verified-db
grep -qF 'Verification OK' /tmp/verified-db
grep -qFx 'Version: 28226' /tmp/verified-db
install -m 0644 -o clamav -g clamav daily.cvd /var/lib/clamav/daily.cvd
cmp daily.cvd /var/lib/clamav/daily.cvd
echo NU-PI-SIGNED-DAILY 28226
apt-get check
source /run/nu/package_check.sh
# This filesystem check runs in a chroot. Its guest cannot create a nested
# user namespace. Test the supplied program with the unprivileged reference VM.
# The read-only ARM64 validation boot runs the native sandbox separately.
install -d -o nobody -g nogroup -m 0700 /tmp/nu-example
runuser -u nobody -- env -i HOME=/tmp/nu-example PATH=/usr/bin:/bin LC_ALL=C.UTF-8 nu_ reference /usr/lib/nu-os/studio/Programs/Signal.nu | tee /tmp/nu-signal.txt
grep -Ex '49([.]0)?' /tmp/nu-signal.txt
grep -Ex '8([.]0)?' /tmp/nu-signal.txt
echo NU-SIGNAL-REFERENCE-PASS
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
