#!/bin/bash
set -uo pipefail
cd /mnt/root
ls -ld /run/live/medium/{pool,dists}/*
cat usr/share/plymouth/themes/spinner/spinner.plymouth
ls usr/share/plymouth/themes/
ls usr/share/xfce4/backdrops || :
ls /usr/share/backgrounds/xfce || :
ls -l /etc/alternatives/desktop-background
ls /usr/share/themes/
ls -lh /usr/share/calamares
cat /etc/default/grub | grep ^GRUB
ls /etc/xdg/autostart/ |grep -E 'locker|screensav|guard|power|bluetooth'
ls -l usr/bin/{timeshift*,synaptic*,gnome-disks,exo-open} || :
cat /run/live/medium/.disk/info 
find /run/live/medium/ -maxdepth 2 -type l -printf '%p -> %l\n'
ls -l /run/live/medium/boot/grub
cat /run/live/medium/boot/grub/theme.cfg
ls -l /run/live/medium/pool/main/s/shim* 
chroot /mnt/root xorriso -indev /dev/sr0 -report_el_torito as_mkisofs || :
find usr/lib -name sources-final -print
find etc -name '*firewall*'
cat etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml || :
chroot /mnt/root /usr/bin/dpkg-query -W -f='${Package} ${Section}\n' | grep -E 'non-free|contrib' || :
ls -lh /run/live/medium/dists/trixie
ls -l etc/apt/sources.list*
ls -la etc/live/config* || :
echo 'CPU'
lscpu | head -15 || :
ls -lah /usr/lib/calamares/modules | head -10 || :
cat /run/live/medium/md5sum.README
ls -l usr/share/doc/lightdm-gtk-greeter || :
ls usr/lib/x86_64-linux-gnu/plymouth || :
ls -lh usr/bin/python3* | head
cat /run/live/medium/.disk/cd_type
find usr/share/applications -iname '*calamares*'
