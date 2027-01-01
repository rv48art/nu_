#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The Debian live builder supplies a private ext4 volume and no NIC.
set -Eeuo pipefail
trap 'echo "Portal stage failed at $LINENO" >&2' ERR
cd /mnt
test "$(blkid -s LABEL -o value /dev/vda)" = NU-SCRATCH
test "$(cat /sys/block/vdb/serial)" = NU-RETURN
test -f root/etc/debian_version
export PATH=/usr/local/sbin:/usr/sbin:/usr/local/bin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8
dir=/mnt/portal
fs=$dir/host
mkdir -p "$dir"/{upper,work,host,nu,proof}
mount -t overlay overlay -o lowerdir=/mnt/root,upperdir=$dir/upper,workdir=$dir/work "$fs"
cleanup(){
 cd /mnt
 for mp in nu input tmp run sys proc dev/pts dev;do
   if mountpoint -q "$fs/$mp";then umount "$fs/$mp"; fi
 done
 if mountpoint -q "$fs";then umount "$fs";fi
}
trap cleanup EXIT
mkdir -p "$fs"/{dev,tmp,proc,sys,run,nu,input}
mount --bind /dev "$fs/dev"
mount -t devpts devpts "$fs/dev/pts"
mount -t proc proc "$fs/proc"
mount -t sysfs -o ro sysfs "$fs/sys"
mount -t tmpfs -o size=160M tmpfs "$fs/run"
mount -t tmpfs -o size=504M,mode=1777 tmpfs "$fs/tmp"
mount --bind "$dir/nu" "$fs/nu"
mount --bind /mnt/source "$fs/input"
mount -o remount,bind,ro "$fs/input"
mkdir -p "$dir/nu"/{home,out}
chown 65534:65534 "$dir/nu" "$dir/nu"/{home,out}
if test -d source/cross;then
 echo "Installing verified cross compiler on a private overlay"
 install -m755 /dev/stdin "$fs/usr/sbin/policy-rc.d" <<'EOF'
#!/bin/sh
exit 101
EOF
 if ! chroot "$fs" /bin/bash -ec '
   export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l
   mkdir -p /run/lock /run/empty
   touch /run/empty.list
   opts=(-o Dir::Etc::sourcelist=/run/empty.list -o Dir::Etc::sourceparts=/run/empty -o APT::Install-Recommends=false -o DPkg::Use-Pty=0 -o Acquire::Retries=0)
   apt-get -y --no-remove install "${opts[@]}" /input/cross/*.deb
   apt-get check "${opts[@]}"
   dpkg --audit
   riscv64-linux-gnu-gcc --version
   test -f /usr/src/linux-source-6.12.tar.xz
 ' >"$dir/proof/cross.log" 2>&1;then tail -28 "$dir/proof/cross.log";exit 1;fi
 tail -6 "$dir/proof/cross.log"
fi
mkdir -p "$dir/nu/in"
cp -r source/build/. "$dir/nu/in/"
if test -d source/guest;then cp -r source/guest "$dir/nu/in/";fi
if test -d source/sdk;then cp -r source/sdk "$dir/nu/in/";fi
if test -d source/assets;then cp -r source/assets "$dir/nu/in/";fi
if test -d source/programs;then cp -r source/programs "$dir/nu/in/";fi
chown -R 65534:65534 "$dir/nu/in"
find "$dir/nu/in" -type d -exec chmod 0755 {} +
find "$dir/nu/in" -type f -exec chmod 0644 {} +
echo "Building isolated RISC-V Linux guest"
rc=0
chroot --userspec=65534:65534 "$fs" /usr/bin/timeout 4700 /bin/bash /nu/in/make-guest.sh >"$dir/proof/kernel.log" 2>&1 || rc=$?
tail -28 "$dir/proof/kernel.log"
df -h /mnt
if test "$rc" = 0;then
 cp "$dir/proof/kernel.log" "$dir/nu/out/kernel.log"
 cp "$dir/proof/cross.log" "$dir/nu/out/cross.log"
 (cd "$dir/nu/out" && tar -cf /dev/vdb -- *)
else
 (cd "$dir/proof" && tar -cf /dev/vdb kernel.log)
 exit "$rc"
fi
echo 'nu_ Linux guest built'
