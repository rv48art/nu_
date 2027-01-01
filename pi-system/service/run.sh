#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -Eeuo pipefail
export TERM=dumb LC_ALL=C.UTF-8 PATH=/usr/sbin:/usr/bin:/sbin:/bin
test -e /nu-builder && test "$(cat /proc/1/comm)" = systemd
test "$(cat /sys/block/vda/serial)" = NU-RETURN && test "$(cat /sys/block/vdb/serial)" = NU-SOURCES
test ! -e /sys/block/vdc && test "$(cat /sys/block/vdb/ro)" = 1
trap 'rc=$?;trap - EXIT; echo "NU-BUILD-RESULT=$rc";sync;sleep 1;systemctl --no-block poweroff' EXIT
trap 'rc=$?;echo "NU-SERVICE-ERROR $LINENO $rc";systemctl show -p Result -p ExecMainStatus -p ConditionResult nu-guard-engine.service; journalctl -u nu-guard-engine.service -n 16 --no-pager || true;exit "$rc"' ERR
echo NU-SERVICE-REAL-INIT
systemctl --version | head -n 1
test -f /etc/nu-service-trial
test "$(findmnt -rn -o FSTYPE /)" = overlay
cd /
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
printf '%s\n' 'nameserver 10.0.2.3' 'options timeout:4 attempts:2' >/etc/nu-resolver
mv -T /etc/nu-resolver /etc/resolv.conf
date -u '+%F %T UTC'
svc=nu-guard-engine.service
timer=nu-guard-engine.timer
s=/var/lib/nu-guard-lts
test ! -e "$s/current.json"
for u in "$svc" "$timer";do
    test "$(systemctl show -p LoadState --value "$u")" = loaded
    test "$(readlink -f "$(systemctl show -p FragmentPath --value "$u")")" = "/usr/lib/systemd/system/$u"
done
test "$(systemctl show -p ProtectSystem --value "$svc")" = strict
for key in PrivateDevices PrivateTmp NoNewPrivileges ProtectHome RestrictSUIDSGID;do
    test "$(systemctl show -p "$key" --value "$svc")" = yes
done
echo NU-SERVICE-RESTRICTIONS-PASS
setpriv --reuid=nobody --regid=nogroup --clear-groups --no-new-privs getent ahostsv4 api.github.com >/dev/null
# Keep the timer and its service loaded together, just as on the desktop.
# An unreferenced one-shot can be unloaded before a later "show" request.
systemctl start "$timer"
systemctl is-active --quiet "$timer"
test "$(systemctl show -p Triggers --value "$timer")" = "$svc"
test "$(systemctl show -p Persistent --value "$timer")" = yes
echo NU-SERVICE-TIMER-HELD
echo NU-SERVICE-ONLINE-START
if test "$(systemctl show -p ExecMainStartTimestampMonotonic --value "$svc")" = 0;then
    echo NU-SERVICE-MANUAL
    systemctl start "$svc"
else
    echo NU-SERVICE-SCHEDULED
    for attempt in {1..100};do
        test "$(systemctl show -p ActiveState --value "$svc")" = activating || break
        sleep 1
    done
fi
python3 -IBS - <<'PY'
from pathlib import Path
assert Path('/var/lib/nu-guard-lts/attempt.json').is_file()
assert Path('/var/lib/nu-guard-lts/current.json').is_file()
print('NU-SERVICE-RECEIPTS-PRESENT')
PY
systemctl show -p ActiveState -p ExecMainStatus -p ExecMainStartTimestampMonotonic -p ConditionResult -p Result "$svc"
test "$(systemctl show -p ConditionResult --value "$svc")" = yes
test "$(systemctl show -p Result --value "$svc")" = success
test "$(systemctl show -p ExecMainStatus --value "$svc")" = 0
test "$(systemctl show -p ExecMainStartTimestampMonotonic --value "$svc")" -gt 0
python3 -IBS - <<'PY'
from pathlib import Path
import time,os,json
s=Path('/var/lib/nu-guard-lts')
def doc(n):
    f=s/n
    assert f.is_file() and f.resolve()==f and f.stat().st_uid==0 and not f.stat().st_mode&0o022
    return json.loads(f.read_bytes())
receipt=doc('current.json')
attempt=doc('attempt.json')
assert attempt['finished'] is True and time.time()-900<receipt['checked']<=attempt['when']<=time.time()+1
assert receipt['architecture']=='amd64' and receipt['version']=='1.4.7'
print('NU-SERVICE-ENGINE-CHECKED',receipt['version'],receipt['checked'])
PY
systemctl is-active --quiet "$timer"
systemctl list-timers --all "$timer" --no-pager
test "$(systemctl show -p SubState --value "$timer")" = waiting
test "$(systemctl show -p Triggers --value "$timer")" = "$svc"
test "$(systemctl show -p Persistent --value "$timer")" = yes
echo NU-SERVICE-TIMER-PASS
echo NU-SERVICE-LIVE-PASS
