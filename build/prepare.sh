#!/bin/bash
set -Eeuo pipefail
trap 'echo "Failed stage at line $LINENO" >&2' ERR
cd /mnt
test "$(blkid -s LABEL -o value /dev/vda)" = NU-SCRATCH
if [ ! -e root/etc/debian_version ]; then
    unsquashfs -processors 5 -no-progress -d root /run/live/medium/live/filesystem.squashfs
fi
test -n "$(ls source/debs/*.deb)"
mkdir -p packages reports
cp -a source/debs/. packages/
mkdir -p root/{proc,sys,dev,run,tmp,nu-debs}
mount --bind /mnt/packages root/nu-debs
mount -o remount,bind,ro root/nu-debs
mount --bind /dev root/dev
mount -t devpts devpts root/dev/pts
mount -t proc proc root/proc
mount -t sysfs -o ro sysfs root/sys
mount -t tmpfs -o size=160M tmpfs root/run
trap 'for mp in nu-debs run sys proc dev/pts dev; do umount root/$mp || :; done' EXIT
install -m 755 /dev/stdin root/usr/sbin/policy-rc.d <<'EOF'
#!/bin/sh
exit 101
EOF
cat > root/tmp/prepare-os <<'EOF'
#!/bin/bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 NEEDRESTART_MODE=l
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
mkdir -p /run/lock /run/empty
touch /run/empty.list
apt_args=(-o Dir::Etc::sourcelist=/run/empty.list -o Dir::Etc::sourceparts=/run/empty -o APT::Install-Recommends=false -o Dpkg::Options::=--force-confold -o DPkg::Use-Pty=0 -o Acquire::Retries=0 -o APT::Get::List-Cleanup=0)
debfiles=()
for f in /nu-debs/*.deb; do
    case "$f" in */ovmf_*) continue;; esac
    debfiles+=("$f")
done
apt-get -y --no-remove install "$@" "${apt_args[@]}" "${debfiles[@]}"
apt-get check "${apt_args[@]}"
if test -f /boot/vmlinuz-6.12.117+deb13-amd64; then
    apt-get -y purge "${apt_args[@]}" linux-image-6.12.117+deb13-amd64
fi
dpkg --audit
test -e /boot/vmlinuz-6.12.122+deb13-amd64
# The Debian live-tools wrapper suppresses update-initramfs on read-only media.
# Construct a fresh initramfs after applying the distro theme and hardware profile.
test -d /lib/modules/6.12.122+deb13-amd64
rm -f /boot/initrd.img-6.12.117+deb13-amd64
apt-get clean
rm -f /usr/sbin/policy-rc.d /tmp/prepare-os
EOF
if ! chroot root /bin/bash /tmp/prepare-os >reports/prepare.log 2>&1;then
 tail -55 reports/prepare.log
 exit 1
fi
tail -12 reports/prepare.log
chroot root dpkg-query -W >reports/packages-updated.txt
ls -lh root/boot
du -xsh root
echo 'Debian base updated'
