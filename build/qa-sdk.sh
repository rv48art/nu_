#!/bin/bash
set -Eeuo pipefail
cd /mnt
test "$(blkid -s LABEL -o value /dev/vda)" = NU-SCRATCH
mkdir -p reports
# Run only against the isolated guest volume. Data are discarded after the test.
mount -t tmpfs -o size=1050M tmpfs root/tmp
mount --bind /dev root/dev
mount -t devpts devpts root/dev/pts
mkdir -p root/dev/shm
mount -t tmpfs -o size=160M,mode=1777 tmpfs root/dev/shm
mount -t proc proc root/proc
mount -t sysfs -o ro sysfs root/sys
mount -t tmpfs -o size=96M tmpfs root/run
trap 'for mp in run sys proc dev/shm dev/pts dev tmp; do umount /mnt/root/$mp || :; done' EXIT
cp -a source/sdk root/tmp/sdk
cp -a source/studio root/tmp/studio
cp -a source/typography source/shared source/oidar root/tmp/
mkdir root/tmp/home
chown -R 65534:65534 root/tmp/{sdk,studio,typography,shared,oidar,home}
chmod 1777 root/tmp
cat >root/tmp/tests <<'EOF'
#!/bin/bash
set -euo pipefail
cd /tmp/sdk
export HOME=/tmp/home PYTHONDONTWRITEBYTECODE=1
ulimit -c 0
ulimit -n 1024
cc -std=c11 -O2 -Wall -Wextra -Wformat -Werror=format-security -D_FORTIFY_SOURCE=3 -fstack-protector-strong -fstack-clash-protection -fPIE -pie -Wl,-z,noexecstack,-z,relro,-z,now -o native native.c -lm -lz -lcrypto
readelf -dW native | grep BIND_NOW
readelf -hW native | grep 'Type:'
readelf -lW native | grep -E 'RELRO|GNU_STACK'
python3 -c 'import cryptography, PySide6, PIL; print(cryptography.__version__,PySide6.__version__,PIL.__version__)'
python3 nu_os.py demo
python3 symbol_reference.py
export OPENBLAS_NUM_THREADS=1
python3 -m unittest discover -v
cd /tmp/studio
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -v
EOF
rc=0
chroot --userspec=65534:65534 root /usr/bin/timeout 900 /bin/bash /tmp/tests >reports/sdk-tests.log 2>&1 || rc=$?
tail -28 reports/sdk-tests.log
cp root/tmp/sdk/native reports/native || :
cp root/tmp/sdk/Symbols.html reports/Symbols.html || :
cp -a root/usr/lib/calamares/modules/sources-{media,final} reports
cp root/usr/bin/{add-calamares-desktop-icon,calamares-install-debian} reports
cp -a root/usr/share/calamares/helpers reports/
cp root/usr/share/common-licenses/GPL-3 reports
cd reports
tar -cf /dev/vdb --ignore-failed-read sdk-tests.log prepare.log packages-updated.txt native Symbols.html add-calamares-desktop-icon calamares-install-debian sources-media sources-final helpers GPL-3
exit $rc
