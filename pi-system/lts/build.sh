#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -Eeuo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 SOURCE_DATE_EPOCH=1798502400
cd /run/nu
sha256sum --quiet -c Input.sha256
test "$(dpkg --print-architecture)" = amd64
for arch in amd64 arm64; do
    before=nu-os-desktop_2.1~rc1-1_$arch.deb
    after=nu-os-desktop_2.1~rc2-1_$arch.deb
    dir=nu-$arch
    test "$(dpkg-deb -f "$before" Package)" = nu-os-desktop
    test "$(dpkg-deb -f "$before" Version)" = 2.1~rc1-1
    test "$(dpkg-deb -f "$before" Architecture)" = "$arch"
    dpkg-deb -R "$before" "$dir"
    (
        cd "$dir"
        test -z "$(find . -type l -print -quit)"
        md5sum --quiet -c DEBIAN/md5sums
        python3 -ISB ../edit_package.py "$arch"
        find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum >DEBIAN/md5sums
        printf 'Installed-Size: %s\n' "$(du --apparent-size -ks usr |cut -f1)" >>DEBIAN/control
        for f in DEBIAN/postinst DEBIAN/postrm DEBIAN/prerm;do dash -n "$f"; done
        find . -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
    )
    dpkg-deb --root-owner-group -Zzstd -z3 --threads-max=2 --build "$dir" "$after"
    dpkg-deb --info "$after"
    dpkg-deb --contents "$after" | grep -E 'guard-lts/seed/|nu-guard-engine|/nu-guard$'
    sha256sum "$after"
    echo "NU-BUILT-$arch"
done
test "$(blockdev --getsize64 /dev/vda)" -gt "$(du -cb nu-os-desktop_2.1~rc2-1_*.deb |tail -1|cut -f1)"
tar -cf /dev/vda nu-os-desktop_2.1~rc2-1_*.deb
echo NU-GUARD-BUILD-PASS
