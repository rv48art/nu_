set -euo pipefail
lsblk
ls /run/live/medium
cat /etc/os-release
cat /etc/calamares/settings.conf | grep -vE '(^#|^$)'
ls -l /etc/calamares/modules
cat /etc/calamares/modules/{unpackfs,packages}.conf || :
cat /etc/apt/sources.list || :
find /etc/skel/ -maxdepth 4
echo 'Extracting system'
if [ ! -e root/etc/debian_version ]; then
 unsquashfs -processors 5 -no-progress -d root /run/live/medium/live/filesystem.squashfs
fi
du -sh root
ls /run/live/medium/pool/main/*/grub*
ls -lah /mnt/root/boot
df -h /mnt
