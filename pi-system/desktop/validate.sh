#!/bin/bash
set -Eeuo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive
cd /run/nu
arch=$(cat arch); name=$(cat name)
case "$arch" in
  amd64) d=vdc; test "$(cat /sys/block/vdc/serial)" = NU-WEIGHTS ;;
  arm64) d=vdd; test "$(cat /sys/block/vdc/ro)" = 0 ;;
  *) exit 2 ;;
esac
test "$(cat /sys/block/$d/ro)" = 1
test "$(blockdev --getsize64 /dev/$d)" = 717158400
a=/tmp/nu-auku-data_2.1~rc1-1_all.deb
echo NU-DPKG-SETUP
if ! dpkg-query -W -f='${db:Status-Abbrev} ${Version}' nu-auku-data 2>/dev/null | grep -q '^ii  2[.]1~rc1-1$';then
    dd if="/dev/$d" of="$a" bs=2M status=none
    sha256sum -c model.sha256
    dpkg-deb -I "$a" | head -n 22
    dpkg -i "$a"
    rm -f -- "$a"
fi
dpkg -i "$name"
test -z "$(dpkg --audit)"
apt-get check
nu_ --version
nu_ status
fc-cache -f /usr/share/fonts/truetype/nu-os
fc-scan --format '%{family}\n' /usr/share/fonts/truetype/nu-os/NuMono-Regular.ttf | grep -F 'nu_ Mono'
sha256sum --quiet -c db/sha256
for k in bytecode main daily; do
    f="db/$k.cvd"
    if command -v sigtool >/dev/null;then sigtool --info "$f" | grep -E 'Version:|Build time:|Verification OK';fi
    dest=/var/lib/clamav/$k.cvd
    if ! test -f "$dest";then install -o clamav -g clamav -m 0644 "$f" "$dest";fi
    cmp "$f" "$dest"
done
test -x /usr/bin/clamscan
install -d -o nobody -g nogroup -m 0700 /tmp/qa /tmp/user-runtime
user(){
    runuser -u nobody -- env -i HOME=/tmp/qa LANG=C.UTF-8 PATH=/usr/bin:/bin LC_ALL=C.UTF-8 XDG_RUNTIME_DIR=/tmp/user-runtime QT_QPA_PLATFORM=offscreen QT_FONT_DPI=96 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 "$@"
}
for p in /usr/lib/nu-os/assistant/nu-* /usr/lib/nu-os/sdk/native /usr/lib/nu-os/studio/workercheck;do
    ldd "$p" > /tmp/links || { cat /tmp/links;exit 1; }
    if grep 'not found' /tmp/links;then exit 2;fi
done
user nu_ guard --json
user nu_ verify
user nu_ check /usr/lib/nu-os/studio/Programs/Signal.nu
user python3 -IB /usr/lib/nu-os/studio/worker.py
user nu_ reference /usr/lib/nu-os/studio/Programs/Signal.nu > /tmp/reference
user nu_ run /usr/lib/nu-os/studio/Programs/Signal.nu > /tmp/native
python3 -IB - <<'PY'
from pathlib import Path
from decimal import Decimal
def signal(f):
    v=[Decimal(k) for k in Path(f).read_text().splitlines()]
    assert len(v)==2 and all(value.is_finite() for value in v)
    return v
assert signal('/tmp/reference')==signal('/tmp/native')==[49,8]
print('Signal.nu 49 and 8 in both VMs')
PY
head -n 4 /tmp/native
echo NU-LANGUAGE-PASS
user python3 -IBu check.py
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
user python3 -IBu ai.py
echo NU-VALIDATION-PASS
