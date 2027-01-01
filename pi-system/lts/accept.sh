#!/bin/bash
set -Eeuo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive
test "$(dpkg-query -W -f='${Version}' nu-os-desktop)" = '2.1~rc2-1'
test "$(dpkg-query -W -f='${Version}' nu-auku-data)" = '2.1~rc1-1'
test "$(systemctl --root=/ is-enabled nu-guard-engine.timer)" = enabled
test -x /usr/bin/nu-guard
test -f /usr/lib/systemd/system/nu-guard-engine.service
test -f /usr/lib/systemd/system/nu-guard-engine.timer
test -z "$(dpkg --audit)"
echo NU-GUARD-INSTALL-PASS
nu_ --version | tee /tmp/version
grep -Fq 'nu_ OS 2.1 RC2' /tmp/version
grep -Fq 'SDK 1.0.90' /tmp/version
test "$(nu_ version)" = "$(cat /tmp/version)"
for module in desktop system_info; do
    grep -Fq '2.1 RC2' "/usr/lib/nu-os/studio/$module.py"
    if grep -Fq '2.1 RC1' "/usr/lib/nu-os/studio/$module.py";then exit 2;fi
done
if grep -Fq 'sudo nu-verify --strict' /usr/lib/nu-os/studio/desktop.py;then exit 2;fi
grep -Fq 'Guard checks for signed ClamAV 1.4 LTS' /usr/lib/nu-os/studio/guard_panel.py
grep -Fq 'Guard checks for signed ClamAV 1.4 LTS' /usr/share/doc/nu-os/index.html
grep -Fq 'Desktop guide / 2.1 RC2' /usr/share/doc/nu-os/index.html
echo NU-RC2-GUIDE-PASS
install -d -o nobody -g nogroup -m 0700 /tmp/qa /tmp/user-runtime
user(){
    runuser -u nobody -- env -i HOME=/tmp/qa LANG=C.UTF-8 PATH=/usr/bin:/bin LC_ALL=C.UTF-8 XDG_RUNTIME_DIR=/tmp/user-runtime QT_QPA_PLATFORM=offscreen QT_FONT_DPI=96 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 "$@"
}
user nu_ guard | tee /tmp/guard-console.txt
grep -Fq 'ClamAV 1.4.7' /tmp/guard-console.txt
user nu_ guard --json | tee /tmp/guard-status.json
python3 -IB - <<'PY'
import json
d=json.load(open('/tmp/guard-status.json'))
assert d['engine'] and d['installed']=='1.4.7' and d['running'] and d['daily']>=28222 and not d['watching']
assert not d['ok'] and not d['engine_current'] and not d['automatic']
print('NU-GUARD-OFFLINE-STATUS-PASS')
PY
rc=0
nu-guard -- /etc/debian_version >/tmp/refuse-root || rc=$?
test "$rc" = 2
rc=0
user nu-guard --update >/tmp/refuse-update || rc=$?
test "$rc" = 2
rc=0
user nu-guard -- /tmp/no-such-nu-file >/tmp/refuse-file || rc=$?
test "$rc" = 2
rc=0
user truncate -s 280M /tmp/qa/test-limit.bin
user nu_ guard -- /tmp/qa/test-limit.bin >/tmp/refuse-limit || rc=$?
test "$rc" = 2
echo NU-GUARD-LIMITS-PASS
echo 'nu_ local QA sample' >/tmp/normal.txt
user nu_ guard /tmp/normal.txt
# Offline antivirus test file from the EICAR standard, written in the VM's tmpfs only.
python3 -IB - <<'PY'
from pathlib import Path
import hashlib
s=b'X5O!P%@AP[4\\PZX54(P^)7CC)7}' + b'$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!' + b'$H+H*'
assert len(s)==68 and hashlib.sha256(s).hexdigest()=='275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f'
Path('/tmp/qa-test.com').write_bytes(s)
PY
rc=0
user nu_ guard /tmp/qa-test.com >/tmp/control || rc=$?
cat /tmp/control
test "$rc" = 1
grep -i 'eicar.*FOUND' /tmp/control
echo NU-GUARD-PASS
