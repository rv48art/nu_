#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Sourced only from the isolated Debian build after the workspace checks.
test "$PWD" = /run/nu
test -e /nu-builder
test ! -e /sys/class/net/eth0
test -n "$kind" && test -n "$mode"
test "$(cat /sys/block/vdc/ro)" = 1
test "$(cat /sys/block/vdc/serial)" = NU-ORIGINAL
disc=/mnt/disc
iso=/mnt/iso
target=/mnt/target
lib=/mnt/lower/usr/lib/x86_64-linux-gnu
test -x "$lib/ld-linux-x86-64.so.2"
tool(){
    local toolname="$1"
    shift
    case "$toolname" in xorriso|mksquashfs) ;; *) return 40;; esac
    "$lib/ld-linux-x86-64.so.2" --library-path "$lib" "/mnt/lower/usr/bin/$toolname" "$@"
}
test -L "$disc/debian" && test "$(readlink "$disc/debian")" = .
modprobe virtio_console
port=
shopt -s nullglob
for round in {1..100}; do
    for target_path in /sys/class/virtio-ports/vport*/name /sys/class/virtio_ports/vport*/name;do
        test "$(cat "$target_path")" = nu.iso || continue
        test -z "$port"
        port="/dev/$(basename "$(dirname "$target_path")")"
    done
    test -n "$port" && break
    sleep .1
done
if test -z "$port" || ! test -c "$port" || test -L "$port";then
    ls -la /sys/class/virt* /dev/vport* /sys/bus/virtio/devices || true
    lsmod | grep -E 'virt|console' || true
    dmesg | grep -E 'virt|console' | tail -20 || true
    exit 42
fi
echo NU-MEDIA-WRITER-READY "$port"
if test "$mode" = media;then
    # Keep the new root and the ISO directory entirely inside the guest.
    # No filesystem from the host and no writable block image are attached here.
    test "$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)" -ge 9500000
    mount -t tmpfs -o size=6350M,nodev tmpfs "$iso"
    (
        cd "$disc"
        shopt -s dotglob
        for item in *;do
            case "$item" in
                md5sum.txt|sha256sum.txt|live|isolinux) continue ;;
            esac
            cp -a -- "$item" "$iso/"
        done
        mkdir "$iso/isolinux"
        for item in isolinux/*;do
            if test "$item" != isolinux/boot.cat;then cp -a -- "$item" "$iso/isolinux/";fi
        done
        mkdir "$iso/live"
        for item in live/*;do
            case "$item" in
                live/filesystem.packages|live/filesystem.squashfs) continue ;;
            esac
            cp -a -- "$item" "$iso/live/"
        done
    )
    test -e "$iso/live/vmlinuz" && test -e "$iso/live/initrd.img"
    test -s "$iso/dists/trixie/Release"
    test ! -e "$iso/isolinux/boot.cat"
    test ! -e "$iso/live/filesystem.squashfs"
    test -s "$iso/.disk/info" && test ! -L "$iso/.disk/info"
    chmod u+w "$iso/.disk/info"
    printf 'nu_ OS 2.0 RC4 / Workspace 2.1 RC3 / %s / amd64\n' "$kind" >"$iso/.disk/info"
    cp filesystem.packages "$iso/live/"
    # All temporary guest bind mounts must already have been detached.
    test "$(findmnt -rn -R -o TARGET "$target" | wc -l)" = 1
    test ! -e "$target/run/nu/nu-os-workspace.deb"
    test ! -e "$target/tmp/nu-test"
    squash_root="$target"
else
    test "$mode" = sample
    mount -t tmpfs -o size=100M,nodev tmpfs "$iso"
    mkdir -p "$iso/boot/grub" "$iso/isolinux" "$iso/live" /run/nu/fixture
    cp -a "$disc/boot/grub/efi.img" "$iso/boot/grub/"
    cp -a "$disc/isolinux/isolinux.bin" "$iso/isolinux/"
    cp Package.json manifest.json /run/nu/fixture/
    squash_root=/run/nu/fixture
fi
echo NU-MEDIA-COMPRESS "$kind" "$mode"
tool mksquashfs "$squash_root" "$iso/live/filesystem.squashfs" -noappend -comp zstd -Xcompression-level 13 -b 1M -processors 3 -mem 512M -no-progress
test -s "$iso/live/filesystem.squashfs"
mount -t squashfs -o loop,ro,nosuid,nodev "$iso/live/filesystem.squashfs" /mnt/build
if test "$mode" = media;then
    cmp manifest.json /mnt/build/usr/share/nu-os/manifest.json
    python3 -IBSu workspace.py compressed "$kind"
else
    cmp manifest.json /mnt/build/manifest.json
fi
umount /mnt/build
(
    cd "$iso"
    find . -type f ! -path './isolinux/isolinux.bin' ! -path './isolinux/boot.cat' ! -name md5sum.txt ! -name sha256sum.txt -print0 | LC_ALL=C sort -z > /run/nu/iso-files
    xargs -0 md5sum </run/nu/iso-files >md5sum.txt
    xargs -0 sha256sum </run/nu/iso-files >sha256sum.txt
    sha256sum --strict --quiet -c sha256sum.txt
    cp sha256sum.txt /run/nu/Files.txt
)
dd if=/dev/vdc of=mbr.bin bs=1 count=432 status=none
test "$(stat -c %s mbr.bin)" = 432
echo NU-MEDIA-BIOS-UEFI "$kind" "$mode"
tool xorriso -as mkisofs -r -V "NU_OS_2_${kind^^}" -J -joliet-long -iso-level 3 -isohybrid-mbr mbr.bin -partition_offset 16 \
    -b isolinux/isolinux.bin -c isolinux/boot.cat -no-emul-boot -boot-load-size 4 -boot-info-table \
    -eltorito-alt-boot -e boot/grub/efi.img -no-emul-boot -isohybrid-gpt-basdat -o - "$iso" | python3 -IBSu emit.py
test -s Written.json
tar -cf /dev/vda "${evidence[@]}" Written.json Files.txt
echo NU-MEDIA-STREAM-PASS
