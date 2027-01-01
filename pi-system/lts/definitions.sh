#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# One outbound trial in a clean Debian live VM. No mounted user data or host ports.
set -Eeuo pipefail
trap 'rc=$?; echo "NU-CHECK-ERROR at $LINENO result $rc"; exit "$rc"' ERR
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8
cd /run/nu
sha256sum --quiet -c Input.sha256
test ! -e /usr/lib/nu-os && test ! -e /var/lib/nu-guard-lts
test "$(dpkg --print-architecture)" = amd64
test -x /usr/bin/curl && test -x /usr/bin/setpriv
test -e /etc/ssl/certs/ca-certificates.crt
test -f nu-os-desktop_2.1~rc2-1_amd64.deb
dpkg-deb --extract nu-os-desktop_2.1~rc2-1_amd64.deb prepared
install -d -m 755 /usr/lib/nu-os
cp -a prepared/usr/lib/nu-os/{sdk,guard-lts,studio} /usr/lib/nu-os/
tool=/usr/lib/nu-os/guard-lts
seed="$tool/seed"
install -d -m 0755 -o nobody -g nogroup /var/lib/clamav
install -m 0644 bytecode.cvd /var/lib/clamav/bytecode.cvd
low(){ setpriv --reuid=nobody --regid=nogroup --clear-groups --no-new-privs env -i HOME=/ LC_ALL=C.UTF-8 PATH=/usr/bin:/bin "$@"; }
fc(){ low env LD_LIBRARY_PATH="/run/nu/bin:$seed/lib" "$@"; }
chmod 755 /run/nu/bin/freshclam
printf '%s\n' 'DatabaseDirectory /var/lib/clamav' 'DatabaseOwner nobody' 'DatabaseMirror database.clamav.net' \
   'TestDatabases yes' 'MaxAttempts 1' 'ConnectTimeout 30' 'ReceiveTimeout 210' >/run/nu/official.conf
fc bin/freshclam --config-file=/run/nu/official.conf --version
fc ldd /run/nu/bin/freshclam | tee /tmp/lib
grep -qF 'libfreshclam.so.3 => /run/nu/bin/libfreshclam.so.3 ' /tmp/lib
grep -qF "libclamav.so.12 => $seed/lib/libclamav.so.12 " /tmp/lib
fc bin/freshclam --config-file=/run/nu/official.conf --help >/tmp/help.txt 2>&1
grep -F -- '--update-db' /tmp/help.txt
modprobe virtio_net
for n in {1..20};do
    adapters=()
    for dev in /sys/class/net/*;do [ "$(basename "$dev")" = lo ] || adapters+=("$(basename "$dev")");done
    if test "${#adapters[@]}" = 1;then break;fi
    sleep .5
done
test "${#adapters[@]}" = 1
dev=${adapters[0]}
ip link set lo up
ip link set "$dev" up
ip address replace 10.0.2.15/24 dev "$dev"
ip route replace default via 10.0.2.2 dev "$dev"
# This temporary live guest has no system resolver service.
printf '%s\n' 'nameserver 10.0.2.3' 'options timeout:4 attempts:2' >/etc/nu-resolver
mv -T /etc/nu-resolver /etc/resolv.conf
date -u '+%F %T UTC'
low getent ahostsv4 api.github.com >/dev/null
low getent ahostsv4 database.clamav.net >/dev/null
echo NU-PUBLIC-CONNECTION
engine=0
python3 -ISB "$tool/refresh.py" --refresh || engine=$?
echo "NU-CHECK-ENGINE $engine"
if test "$engine" = 0;then
    low python3 -ISB prepared/usr/bin/nu-guard --json >/run/nu/guard-live.json
    python3 -IBS - <<'PY'
import json
from pathlib import Path
d=json.loads(Path('guard-live.json').read_bytes())
assert d['engine_current'] and d['engine'] and d['installed']=='1.4.7' and not d['watching']
print('NU-GUARD-ONLINE-ENGINE',d['installed'],d['engine_check'])
PY
fi
echo NU-FRESHCLAM-CHECK
fc /run/nu/bin/freshclam --stdout --config-file=/run/nu/official.conf --update-db=daily
test -s /var/lib/clamav/daily.cvd
test ! -L /var/lib/clamav/daily.cvd
install -m 0644 /var/lib/clamav/daily.cvd daily.cvd
test "$(stat -c %s daily.cvd)" -lt 48000000
fc "$seed/bin/sigtool" --info /run/nu/daily.cvd | tee /tmp/daily
grep -qF 'Verification OK' /tmp/daily
fc "$seed/bin/clamscan" --official-db-only=yes --database=/run/nu/daily.cvd /etc/debian_version
sha256sum daily.cvd
tar -cf /dev/vda daily.cvd
echo NU-DAILY-SIGNED
