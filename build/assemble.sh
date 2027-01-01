#!/bin/bash
set -Eeuo pipefail
umask 022
trap 'echo "Assemble failed at $LINENO" >&2' ERR
cd /mnt
test "$(blkid -s LABEL -o value /dev/vda)" = NU-SCRATCH
test "$(cat /sys/block/vdb/serial)" = NU-RETURN
mode=${1:-image}
case "$mode" in
    image) edition=$(cat source/edition) ;;
    --package-only) edition=Open ;;
    *) exit 2 ;;
esac
case "$edition" in Open|Hardware) ;; *) exit 2;; esac
export LC_ALL=C.UTF-8
base=/run/live/medium
mkdir -p reports tools
for deb in packages/{xorriso,libisoburn*,libisofs*,libburn*,libjte*}_*.deb;do
    if test -f "$deb";then dpkg-deb -x "$deb" tools;fi
done
xorriso(){
 LD_LIBRARY_PATH=/mnt/tools/usr/lib/x86_64-linux-gnu /mnt/tools/usr/bin/xorriso "$@"
}
xorriso -version
mkdir -p fs
test -z "$(ls -A fs)"
mkdir -p tmp-iso
# These directories are disposable output on the private NU-SCRATCH volume.
rm -rf /mnt/tmp-iso/upper /mnt/tmp-iso/work /mnt/tmp-iso/files /mnt/tmp-iso/workspace
mkdir -p tmp-iso/{upper,work,files}
mount -t overlay overlay -o lowerdir=/mnt/root,upperdir=/mnt/tmp-iso/upper,workdir=/mnt/tmp-iso/work fs
mount --bind /dev fs/dev
mount -t devpts devpts fs/dev/pts
mkdir -p fs/dev/shm
mount -t tmpfs -o mode=1777,size=160M tmpfs fs/dev/shm
mount -t proc proc fs/proc
mount -t sysfs -o ro sysfs fs/sys
mount -t tmpfs -o size=160M tmpfs fs/run
# Stage the two local models and the compressed package on the private
# guest disk. Never include these temporary copies in the SquashFS.
install -d -m1777 tmp-iso/workspace
mount --bind /mnt/tmp-iso/workspace fs/tmp
cleanup(){
    cd /mnt
    for mp in tmp run sys proc dev/shm dev/pts dev;do
        if mountpoint -q "fs/$mp";then umount "fs/$mp";fi
    done
    if mountpoint -q fs; then umount fs; fi
}
trap cleanup EXIT
mkdir -p fs/tmp/nu-build/app/usr/lib/nu-os fs/tmp/nu-build/app/usr/share/doc/nu-os
touch fs/tmp/nu-build/marker
if [ "$mode" = image ]; then
    mkdir fs/tmp/nu-build/guard-seed
    cp source/guard/{*.cvd,*.deb,*.deb.sig,cisco-talos.gpg} fs/tmp/nu-build/guard-seed/
else
    mkdir -p source/boot
fi
cp -a source/build/{artwork.py,customize.sh,render.py,attest.py,finish_disk.py} fs/tmp/nu-build/
# Windows checkout modes are not meaningful Unix permissions. Normalise
# the payload before copying configuration or building the hybrid ISO.
chown -R root:root source/overlay source/boot
find source/overlay source/boot -type d -exec chmod 0755 {} +
find source/overlay source/boot -type f -exec chmod 0644 {} +
cp -a source/overlay/etc/. fs/etc/
if [ "$mode" = image ]; then
    mkdir -p fs/usr/share/grub/themes/nu
    sed -e 's@../splash.png@splash.png@' -e 's/width = 36%/width = 43%/' source/boot/boot/grub/live-theme/theme.txt >fs/usr/share/grub/themes/nu/theme.txt
fi
cp -a source/overlay/usr/. fs/tmp/nu-build/app/usr/
app=fs/tmp/nu-build/app/usr
lib="$app/lib/nu-os"
cp -a source/sdk source/studio "$lib/"
install -Dm0644 "$lib/studio/Games/yolk/brand/wordmark.png" "$app/share/pixmaps/nu-yolk.png"
install -Dm0644 "$lib/studio/Games/globe/branding/paradise_emblem_light_1024.png" "$app/share/pixmaps/nu-globe.png"
if [ "$mode" = image ]; then
    test -s source/games/SHA256SUMS
    cp -a source/games "$lib/"
    install -Dm0644 source/tools/nu.py "$lib/tools/nu.py"
    install -Dm0644 source/tools/apphost.py "$lib/tools/apphost.py"
    install -Dm0644 source/tools/LICENSE "$lib/LICENSE"
    install -d "$lib/tools/app"
    install -m0644 source/tools/app/{Nu.java,Machine.java,Program.java,mark.xml} "$lib/tools/app/"
fi
install -m0644 source/shared/auku/*.nu source/shared/auku/commands.tsv source/oidar/nu/Oidar.nu "$lib/studio/Assistant/"
# The offline workers are built and tested once in build/assistant.sh.
(cd assistant-ready && sha256sum -c SHA256SUMS)
install -d "$lib/assistant"
install -m0644 assistant-ready/{nu-dictate,nu-model,Qwen3-0.6B-Q8_0.gguf,ggml-tiny.bin,SHA256SUMS} "$lib/assistant/"
install -m0644 source/desktop/inputs.json "$lib/assistant/"
install -Dm0644 source/typography/fonts/NuMono-Regular.ttf "$app/share/fonts/truetype/nu-os/NuMono-Regular.ttf"
install -m0644 source/typography/fonts/OFL.txt "$app/share/doc/nu-os/OFL-NuMono.txt"
cmp source/typography/fonts/NuMono-Regular.ttf "$lib/sdk/fonts/NuMono-Regular.ttf"
cmp source/typography/fonts/OFL.txt "$lib/sdk/fonts/OFL.txt"
find fs/tmp/nu-build -type d -exec chmod 0755 {} +
find fs/tmp/nu-build -type f -exec chmod 0644 {} +
chroot fs /bin/bash /tmp/nu-build/customize.sh "$edition" "$mode" 2>&1 | tee reports/customize.log
if [ "$mode" = --package-only ]; then
    cp fs/tmp/nu-build/nu-os-workspace.deb reports/
    tar -cf /dev/vdb reports/{nu-os-workspace.deb,customize.log}
    exit
fi
gen=fs/tmp/nu-build/generated
kernel=$(cat "$gen/kernel")
out=$(cat "$gen/filename")
cp "$gen"/{nu-trace.json,label,uefi.cfg,bios.cfg,services-live,services-installed,nftables.conf,sysctl.conf,privacy-apt,privacy-sudo,privacy-limits,sources.list,clamd.conf,freshclam.conf} reports/
cat "$gen/uefi.cfg" >>source/boot/boot/grub/grub.cfg
cat "$gen/bios.cfg" >>source/boot/isolinux/isolinux.cfg
cp source/boot/boot/grub/grub.cfg fs/tmp/nu-build/grub.cfg
chroot fs grub-script-check /tmp/nu-build/grub.cfg
cp fs/usr/share/nu-os/{manifest.json,firewall.json} reports/
cp fs/tmp/nu-build/{nu-os-workspace.deb,init-files,init.log} reports/
cp fs/boot/vmlinuz-$kernel reports/kernel
cp fs/usr/share/backgrounds/nu-black.png reports/nu-black.png
chroot fs dpkg-query -W >reports/filesystem.packages
chroot fs dpkg-query -W -f='${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\t${Section}\n' >reports/manifest.tsv
for mp in tmp run sys proc dev/shm dev/pts dev;do umount "fs/$mp";done
iso=/mnt/tmp-iso/files
cp -a "$base"/{boot,EFI,isolinux,.disk} "$iso/"
mkdir -p "$iso"/{pool,live,dists/trixie/main/binary-amd64}
cp -a "$base"/pool/main "$iso"/pool/
chmod -R u+w "$iso"
python3 -IB source/build/refresh_pool.py "$kernel" |tee reports/refresh.log
rm -f "$iso"/isolinux/{boot.cat,menu.cfg,stdmenu.cfg,install.cfg,live.cfg,utilities.cfg}
rm -f "$iso"/boot/grub/{install.cfg,install_start.cfg}
cp -a source/boot/. "$iso/"
cp fs/usr/share/backgrounds/nu-grub.png "$iso"/boot/grub/splash.png
cp fs/usr/share/backgrounds/nu-bios.png "$iso"/isolinux/splash.png
cp fs/usr/share/backgrounds/selected_c.png "$iso"/boot/grub/live-theme/
cp fs/boot/vmlinuz-$kernel "$iso"/live/vmlinuz
cp fs/boot/initrd.img-$kernel "$iso"/live/initrd.img
cp reports/filesystem.packages "$iso"/live/
cp reports/label "$iso"/.disk/info
echo 'nu_ OS' >"$iso"/.disk/generator
ln -s . "$iso"/debian
(
 cd "$iso"
 apt-ftparchive packages pool/main >dists/trixie/main/binary-amd64/Packages
 cp dists/trixie/main/binary-amd64/Packages /mnt/reports/installer.Packages
 gzip -9nc dists/trixie/main/binary-amd64/Packages >dists/trixie/main/binary-amd64/Packages.gz
 apt-ftparchive -o APT::FTPArchive::Release::Suite=stable -o APT::FTPArchive::Release::Codename=trixie \
   -o APT::FTPArchive::Release::Components=main -o APT::FTPArchive::Release::Architectures=amd64 \
   -o APT::FTPArchive::Release::Origin=nu-os release dists/trixie >dists/trixie/Release
 ln -s trixie dists/stable
)
echo 'Compressing files'
mksquashfs fs "$iso"/live/filesystem.squashfs -noappend -comp zstd -Xcompression-level 13 -b 1M -processors 5 -mem 1050M -no-progress
cleanup
trap - EXIT
(
 cd "$iso"
 find . -type f ! -path './isolinux/isolinux.bin' ! -path './isolinux/boot.cat' ! -name md5sum.txt ! -name sha256sum.txt -print0 | sort -z > /mnt/iso-files
 xargs -0 md5sum </mnt/iso-files >md5sum.txt
 xargs -0 sha256sum </mnt/iso-files >sha256sum.txt
)
dd if=/dev/sr0 of=mbr.bin bs=1 count=432 status=none
echo 'Writing BIOS and UEFI hybrid'
xorriso -as mkisofs -r -V "NU_OS_2_${edition^^}" -J -joliet-long -iso-level 3 -isohybrid-mbr mbr.bin -partition_offset 16 \
  -b isolinux/isolinux.bin -c isolinux/boot.cat -no-emul-boot -boot-load-size 4 -boot-info-table \
  -eltorito-alt-boot -e boot/grub/efi.img -no-emul-boot -isohybrid-gpt-basdat -o "$out" "$iso"
xorriso -indev "$out" -report_el_torito plain -report_system_area plain >reports/boot-entries.txt
cat reports/boot-entries.txt
sha256sum "$out" |tee "$out.sha256"
tar -cf /dev/vdb "$out" "$out.sha256" reports/{manifest.json,firewall.json,refresh.log,installer.Packages,nu-trace.json,uefi.cfg,bios.cfg,services-live,services-installed,nftables.conf,sysctl.conf,privacy-apt,privacy-sudo,privacy-limits,sources.list,clamd.conf,freshclam.conf,filesystem.packages,manifest.tsv,customize.log,nu-os-workspace.deb,boot-entries.txt,init.log,nu-black.png}
echo 'Image ready'
