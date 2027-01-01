#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -Eeuo pipefail
trap 'echo "Guest compile failed at $LINENO" >&2' ERR
cd /nu
export HOME=/nu/home PATH=/usr/bin:/bin:/usr/sbin LC_ALL=C.UTF-8 SOURCE_DATE_EPOCH=1797811200 PYTHONDONTWRITEBYTECODE=1
export KBUILD_BUILD_TIMESTAMP='Mon Dec 21 00:00:00 UTC 2026' KBUILD_BUILD_USER=nu KBUILD_BUILD_HOST=portal KBUILD_BUILD_VERSION=1
export ARCH=riscv CROSS_COMPILE=riscv64-linux-gnu-
umask 022
ulimit -c 0
if test -d /input/rv64;then
 mkdir -p target
 for f in /input/rv64/*.deb;do dpkg-deb -x "$f" target;done
fi
test -e target/usr/bin/busybox || test -e target/bin/busybox
find target -name fw_jump.bin -o -name fw_dynamic.bin -o -name busybox
if ! test -f linux-source-6.12/Makefile;then
 tar xf /usr/src/linux-source-6.12.tar.xz
fi
# Start with a new detached staging tree. Never reuse an earlier /init.
test "$(pwd -P)" = /nu && ! test -L rootfs
if test -d rootfs;then rm -rf --one-file-system -- /nu/rootfs;fi
mkdir -p rootfs/{bin,dev,etc,proc,sys,tmp,home,run,usr/share/nu,sbin,root}
busy=target/usr/bin/busybox
test -f "$busy"
readelf -h "$busy"|grep -E 'Machine:.*RISC-V'
install -m755 "$busy" rootfs/bin/busybox
for name in sh ash cat mkdir mount umount ls ln sleep date uname free sync dmesg echo ps id pwd whoami cd rm cp mv cat clear find head tail env printf mkdir cp wc grep top vi chmod touch df reboot poweroff true false kill yes seq cut tr dd tee more stat uname sed awk od strings less hexdump stty basename dirname which du nohup tar gzip gunzip sha256sum sort uniq xargs true false head tail uptime readlink realpath expr test echo ip ifconfig route netstat nslookup hostname;do
 if test "$name" != 'busybox';then ln -sf busybox "rootfs/bin/$name";fi
done
test -x rootfs/bin/busybox
chmod 1777 rootfs/tmp
printf 'NAME="nu_ OS"\nID=nu-portal\nPRETTY_NAME="nu_ OS · Portal Linux"\nVERSION_ID=0.2.2\n' >rootfs/etc/os-release
printf 'root:x:0:0:root:/root:/bin/sh\nnu:x:1000:1000:nu:/home/nu:/bin/sh\n' >rootfs/etc/passwd
printf 'root:x:0:\nnu:x:1000:\n' >rootfs/etc/group
echo portal >rootfs/etc/hostname
echo '127.0.0.1 localhost portal' >rootfs/etc/hosts
printf 'nameserver 192.168.0.1\noptions timeout:4 attempts:2 single-request\n' >rootfs/etc/resolv.conf
printf 'hosts: files dns\n' >rootfs/etc/nsswitch.conf
install -Dm644 /etc/ssl/certs/ca-certificates.crt rootfs/etc/ssl/certs/ca-certificates.crt
install -Dm644 /usr/share/doc/ca-certificates/copyright rootfs/usr/share/doc/ca-certificates/copyright
mkdir -p rootfs/usr/lib/ssl
ln -s /etc/ssl/certs/ca-certificates.crt rootfs/usr/lib/ssl/cert.pem
bash in/guest/build.sh
# A separate immutable system volume keeps boot independent of the total SDK size.
# Timestamp and ownership normalization make ROM output reproducible.
env -u SOURCE_DATE_EPOCH mksquashfs rootfs out/system.squashfs -noappend -all-root -no-xattrs \
    -all-time "$SOURCE_DATE_EPOCH" -mkfs-time "$SOURCE_DATE_EPOCH" -processors 3 -mem 280M \
    -no-progress -comp lz4 -Xhc -b 65536 -p "dev/console c 600 0 0 5 1" -p "dev/null c 666 0 0 1 3"
cd /nu/linux-source-6.12
if ! test -e .config || ! cmp -s /nu/in/kconfig.sh /nu/last-config;then
 make -s allnoconfig
 bash /nu/in/kconfig.sh
 make -s olddefconfig
 cp /nu/in/kconfig.sh /nu/last-config
fi
for k in 64BIT MMU RISCV_SBI FPU BINFMT_ELF SQUASHFS SQUASHFS_LZ4 DEVTMPFS PROC_FS TTY SERIAL_8250_CONSOLE SERIAL_OF_PLATFORM PCI PCI_HOST_GENERIC BLK_DEV_NVME EXT4_FS FB FB_SIMPLE INET NETDEVICES R8169 REALTEK_PHY; do
 if ! grep -q "^CONFIG_$k=y" .config;then echo "Missing CONFIG_$k";exit 1;fi
done
make -s -j5 Image
# OpenSBI fw_jump moves the DTB to 0x82200000, exactly 32 MiB after the image base.
# Reject a guest that would overlap it, including its BSS.
span=$(od -An -tu8 -j16 -N8 arch/riscv/boot/Image)
echo "Kernel span $span"
test "$span" -gt 0 && test "$span" -lt 33554432 || { echo "Guest reaches the DTB"; exit 1; }
install -m644 arch/riscv/boot/Image /nu/out/Image
install -m644 .config /nu/out/kernel.config
cd /nu
sbi=target/usr/lib/riscv64-linux-gnu/opensbi/generic/fw_jump.bin
test -n "$sbi"
install -m644 "$sbi" out/fw_jump.bin
if ! test -f out/home.ext4;then
 truncate -s 96M out/home.ext4
 mkdir -p home-template/nu
 E2FSPROGS_FAKE_TIME=1797811200 mkfs.ext4 -q -F -m 0 -b 4096 -d home-template -O '^orphan_file' -E lazy_itable_init=0,lazy_journal_init=0 -L NU-HOME -U 3c22aae3-0aab-4e16-9389-20d7c3aeeb01 out/home.ext4
fi
(cd out && sha256sum Image fw_jump.bin system.squashfs home.ext4 kernel.config > SHA256SUMS && cat SHA256SUMS)
