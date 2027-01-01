#!/bin/bash
set -Eeuo pipefail
trap 'rc=$?; echo "NU-PI-VERIFICATION-ERROR at $LINENO result $rc"; exit "$rc"' ERR
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1
test -x /usr/sbin/runuser
command -v runuser
command -v dpkg
command -v nu_
cd /run/nu
sha256sum --quiet -c Input.sha256
test "$(dpkg --print-architecture)" = arm64
test "$(cat /etc/machine-id)" = uninitialized
test ! -e /run/systemd/system
# Verify both independent data digests first and time the raw package check.
# This fills the guest page cache on a slow USB host. Run the installed
# verifier as shipped as well, including its unchanged 420-second limit.
test "$(dpkg-query -W -f='${Version}' nu-os-desktop)" = '2.1~rc4-1'
test "$(dpkg-query -W -f='${Version}' nu-auku-data)" = '2.1~rc1-1'
test "$(cat /sys/block/vda/ro)" = 1
t0=$SECONDS
(
  cd /usr/lib/nu-os
  sha256sum --strict -c - <<'HASH'
9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031  assistant/Qwen3-0.6B-Q8_0.gguf
be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21  assistant/ggml-tiny.bin
HASH
)
echo NU-PI-AUKU-SHA256-PASS "$((SECONDS-t0))"
t1=$SECONDS
dpkg --verify nu-auku-data > /tmp/verify-data.log 2>&1 || { cat /tmp/verify-data.log; exit 24; }
if test -s /tmp/verify-data.log;then cat /tmp/verify-data.log;exit 25;fi
echo NU-PI-AUKU-DPKG-PASS "$((SECONDS-t1))"
# Check the desktop package separately as well. Keep the original application
# time limit and capture the outcome on this shared USB build host.
t2=$SECONDS
echo NU-PI-DESKTOP-DPKG-START
dpkg --verify nu-os-desktop > /tmp/verify-desktop.log 2>&1 || { cat /tmp/verify-desktop.log; exit 26; }
if test -s /tmp/verify-desktop.log;then cat /tmp/verify-desktop.log;exit 27;fi
echo NU-PI-DESKTOP-DPKG-PASS "$((SECONDS-t2))"
t3=$SECONDS
nu_ verify
echo NU-PI-ALL-VERIFIED "$((SECONDS-t3))"
# The guest used the native sandbox before entering this script.
# Independently verify the same supplied program in the reference runtime.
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
echo NU-PI-AFTER-READBACK
. ./accept.sh
python3 -ISBu candidate.py
user python3 -IBu check.py
. ./games.sh
test -z "$(dpkg -V nu-os-desktop nu-auku-data)"
cd /tmp/qa
test "$(find . -maxdepth 1 -name '*.png' | wc -l)" = 13
cp /tmp/guard-status.json Guard.json
tar -cf /dev/vdc Guard.json *.png
echo NU-PI-VIEWS-GUARD-PASS
