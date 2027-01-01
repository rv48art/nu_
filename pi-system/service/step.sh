#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The Debian live system and both systemd trials exist only in the guest RAM.
set -Eeuo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8
trap 'rc=$?; echo "NU-SERVICE-PREPARATION-ERROR $LINENO $rc"; exit "$rc"' ERR
test -e /nu-builder && test "$PWD" = /run/nu
test "$(cat /sys/block/vda/serial)" = NU-RETURN && test "$(cat /sys/block/vdb/serial)" = NU-SOURCES
test ! -e /sys/block/vdc && test "$(cat /sys/block/vdb/ro)" = 1
test "$(dpkg --print-architecture)" = amd64
test "$(findmnt -rn -o FSTYPE /)" = overlay
test -x /usr/bin/curl && test -x /usr/bin/setpriv && test -x /usr/bin/systemd-analyze
test -e /etc/ssl/certs/ca-certificates.crt
sha256sum --quiet -c Input.sha256
for arch in arm64 amd64;do
    pkg="nu-os-desktop_2.1~rc3-2_$arch.deb"
    test "$(dpkg-deb -f "$pkg" Version)" = 2.1~rc3-2
    test "$(dpkg-deb -f "$pkg" Architecture)" = "$arch"
    dest="trial-$arch"
    dpkg-deb -R "$pkg" "$dest"
    (
        cd "$dest"
        md5sum --quiet -c DEBIAN/md5sums
        test -z "$(find . -type l -print -quit)"
        test usr/lib/nu-os/volt/yolk-volt -ef usr/lib/nu-os/volt/yolk-volt-1bit
        sha256sum usr/lib/systemd/system/nu-guard-engine.{service,timer}
        cmp usr/lib/systemd/system/nu-guard-engine.service ../unit.txt
    )
    echo NU-SERVICE-PACKAGE-CHECK "$arch"
done
test ! -e /usr/lib/nu-os && test ! -e /var/lib/nu-guard-lts
u=/usr/lib/systemd/system
test ! -e "$u/nu-guard-engine.timer" && test ! -e "$u/nu-guard-engine.service"
install -d -m 755 /usr/lib/nu-os
cp -a trial-amd64/usr/lib/nu-os/{sdk,guard-lts,studio} /usr/lib/nu-os/
install -m 0644 trial-amd64/usr/lib/systemd/system/nu-guard-engine.{service,timer} "$u"
install -d -m 0755 -o nobody -g nogroup /var/lib/clamav
install -m 0644 daily.cvd /var/lib/clamav/daily.cvd
test -x /usr/bin/python3
systemd-analyze verify --man=no "$u/nu-guard-engine.service" "$u/nu-guard-engine.timer" >verify.log 2>&1 || { tail -n 20 verify.log;exit 17; }
if grep -iE 'nu-guard-engine|Unknown (key|lvalue).*Condition' verify.log;then exit 18;fi
echo NU-SERVICE-STATIC-VERIFIED
test ! -e /etc/nu-service-trial
test ! -e /etc/systemd/system/nu-service-trial.target
install -m 0700 run.sh /etc/nu-service-trial
cat >/etc/systemd/system/nu-service-trial.target <<'EOF'
[Unit]
Description=VM-only Guard verification
Requires=basic.target
Wants=nu-service-trial.service
After=basic.target
EOF
cat >/etc/systemd/system/nu-service-trial.service <<'EOF'
[Unit]
Description=Confirm nu_ Guard startup in this temporary VM
After=basic.target nu-guard-engine.service
[Service]
Type=oneshot
StandardOutput=tty
StandardError=tty
TTYPath=/dev/ttyS0
TimeoutStartSec=850
ExecStart=/bin/bash /etc/nu-service-trial
EOF
modprobe virtio_net
echo NU-SERVICE-PREPARED
