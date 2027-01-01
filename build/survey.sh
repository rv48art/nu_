set -euo pipefail
cd /mnt/root
ls -ld bin usr/sbin/policy-rc.d || :
cat /etc/calamares/modules/{users,bootloader}.conf 
find /etc /usr -name '*calamares*' -o -name '*debian-live*' | head -55 || :
find etc -iname '*live*' -o -name '*splash*'
ls -lah /run/live/medium/{pool,dists,trixie,firmware}/ | head -50 || :
ls /run/live/medium/.disk
xxd -l 200 /run/live/medium/.disk/info || :
cat /run/live/medium/md5sum.README
head -10 /run/live/medium/sha256sum.txt
ls -l /run/live/medium/boot/grub
cat etc/apt/sources.list
find etc/apt -type f | head -25
ls -l etc/skel
ls -l usr/share/desktop-base; ls -l usr/share/plymouth/themes
mkdir -p /mnt/ref
cd /mnt/root
tar -cf /dev/vdb --ignore-failed-read etc/calamares etc/xdg/xfce4 etc/xdg/autostart etc/lightdm etc/apt etc/default/grub usr/share/calamares/branding/debian usr/lib/calamares/modules/sources-final usr/lib/calamares/modules/sources-media usr/lib/live/config usr/share/applications/install-debian.desktop usr/share/applications/calamares.desktop usr/share/plymouth/themes/lines var/lib/dpkg/status usr/share/common-licenses/GPL-3
