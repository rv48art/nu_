# Read-only diagnostics for the isolated Linux installer and installed guest.
push "eventfiles|sudo ls -la /var/lib/nu-events"
print
push "events|sudo journalctl -u nu-watch -u nu-scanner --no-pager -n 16"
print
push "scanlogs|sudo journalctl -u nu-scanner --no-pager -g FOUND -n 12"
print
push "limits|sudo journalctl -b --no-pager -g Heuristics -n 12"
print
push "recent|sudo journalctl -b --no-pager -p err -n 10"
print
push "filter|sudo nft list tables"
print
push "modules|cat /sys/kernel/security/lockdown"
print
push "protection|sudo aa-status --enabled"
print
push "discs|findmnt /boot/efi"
print
push "sigs|sudo ls -l /var/lib/nu-definitions"
print
push "defversion|sigtool --info /var/lib/nu-definitions/daily.cvd"
print
push "guardunits|systemctl is-active nu-scanner nu-watch"
print
push "schedule|systemctl list-timers --all --no-pager"
print
push "hwtime|sudo hwclock --show"
print
push "pkg|dpkg-query -W nu-os-release nu-os-workspace util-linux-extra"
print
push "systemid|grep PRETTY_NAME /etc/os-release"
print
push "stamp|ls -la /etc/apt/sources.list.d"
print
push "clocklog|sudo journalctl -b --no-pager -g hwclock -n 8"
print
push "uefifiles|sudo ls -l /boot/efi/EFI/debian"
print
push "passwordstate|sudo passwd -S root"
print
push "sockets|ss -lnt"
print
push "firmwarestate|sudo efibootmgr"
print
halt
