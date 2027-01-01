#!/bin/bash
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 NEEDRESTART_MODE=l
export PATH=/usr/local/sbin:/usr/sbin:/usr/local/bin:/usr/bin:/sbin:/bin
trap 'echo "Customization failed at $LINENO" >&2' ERR
cd /
test -f /tmp/nu-build/marker
edition=$1
case "$edition" in Open|Hardware) ;; *) exit 2 ;; esac
echo 'Building nu_ native runtime'
cd /tmp/nu-build/app/usr/lib/nu-os/sdk
cc -std=c11 -O2 -Wall -Wextra -Wformat -Werror=format-security -D_FORTIFY_SOURCE=3 -fstack-protector-strong -fstack-clash-protection -fPIE -pie -Wl,-z,noexecstack,-z,relro,-z,now -o native native.c -lm -lz -lcrypto
cc -std=c11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=3 -fstack-protector-strong -fstack-clash-protection -fPIE -pie -Wl,-z,noexecstack,-z,relro,-z,now -o ../studio/workercheck ../studio/workercheck.c
readelf -dW native |grep BIND_NOW
readelf -lW native |grep -E 'RELRO|GNU_STACK'
find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum >SHA256SUMS
cd /tmp/nu-build
gen=/tmp/nu-build/generated
install -d -o nobody -g nogroup -m0755 "$gen"
runuser -u nobody -- /usr/bin/python3 -IB /tmp/nu-build/render.py "$edition"
chown -R root:root "$gen"
kernel=$(cat "$gen/kernel")
install -m0644 "$gen/curves.json" app/usr/lib/nu-os/studio/curves.json
mkdir -p app/DEBIAN app/usr/share/fonts/truetype/nu-os
cp app/usr/lib/nu-os/sdk/fonts/*.ttf app/usr/share/fonts/truetype/nu-os/
cat >app/DEBIAN/control <<EOF
Package: nu-os-workspace
Version: 2.0~rc4-3
Architecture: amd64
Maintainer: nu_ OS project <maintainers@nu-os.invalid>
Section: devel
Priority: optional
Depends: ffmpeg, poppler-utils, firefox-esr, shared-mime-info, fontconfig, libstdc++6, python3, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, python3-pyside6.qtmultimedia, python3-pyside6.qtmultimediawidgets, python3-pyside6.qttexttospeech, vlc, python3-cryptography, python3-pil, python3-numpy, python3-opencv, python3-qrcode, libssl3t64, zlib1g, libseccomp2, bubblewrap, util-linux, xfce4-session, xfce4-terminal, xfce4-appfinder, thunar, python3-gi, gir1.2-nm-1.0, network-manager, network-manager-gnome, wireguard-tools
Description: nu_ OS workspace, Studio, 84 symbols and language SDK
 Includes nu_ Mono, local inference and dictation workers, interactive
 desktop tools and the native Linux build of the 1.0.90 SDK.
EOF
find app -type d -exec chmod 755 {} +
find app -type f -exec chmod 644 {} +
chmod 755 app/usr/lib/nu-os/assistant/{nu-model,nu-dictate}
chmod 755 app/usr/local/bin/* app/usr/lib/nu-os/studio/workercheck app/usr/lib/nu-os/sdk/native app/usr/lib/nu-os/sdk/*.sh
if [ -d app/usr/lib/nu-os/games ]; then
    (cd app/usr/lib/nu-os/games && sha256sum --quiet -c SHA256SUMS)
    chmod 755 app/usr/lib/nu-os/games/*/*.x86_64
fi
chown -R root:root app
dpkg-deb --root-owner-group -Zzstd -z3 --threads-max=2 --build app nu-os-workspace.deb
dpkg --install nu-os-workspace.deb
(cd /usr/lib/nu-os/assistant && sha256sum -c SHA256SUMS)
font=/usr/share/fonts/truetype/nu-os/NuMono-Regular.ttf
test -s /usr/share/doc/nu-os/OFL-NuMono.txt
face=$(fc-scan --format '%{family[0]}|%{style[0]}|%{spacing}' "$font")
echo "Installed face $face"
test "$face" = 'nu_ Mono|Regular|100'
fc-cache -f /usr/share/fonts/truetype/nu-os
for family in "nu_ Mono" sans-serif monospace system-ui; do
    match=$(fc-match --format '%{file}' "$family")
    echo "Font match $family -> $match"
    test "$match" = "$font"
done
sha256sum "$font" /usr/share/doc/nu-os/OFL-NuMono.txt
python3 -IB -c 'from PySide6 import QtMultimedia, QtMultimediaWidgets, QtTextToSpeech; print("Qt media and speech bindings loaded")'
test -x /usr/bin/vlc
test -x /usr/bin/wg
test -x /usr/bin/nm-connection-editor
python3 -IB -c 'import gi; gi.require_version("NM","1.0"); from gi.repository import NM; assert callable(NM.conn_wireguard_import); print("NetworkManager WireGuard import available")'
if [ "${2:-image}" = --package-only ]; then exit 0; fi
install -Dm0644 "$gen/sysctl.conf" /etc/sysctl.d/70-nu-desktop.conf
install -m0644 "$gen/nftables.conf" /etc/nftables.conf
for policy in clamd.conf freshclam.conf;do
    cmp "/etc/nu-guard/$policy" "$gen/$policy"
    install -m0644 "$gen/$policy" "/etc/nu-guard/$policy"
done
install -Dm0440 "$gen/privacy-sudo" /etc/sudoers.d/70-nu-session
install -Dm0644 "$gen/privacy-apt" /etc/apt/apt.conf.d/90nu-trust
install -Dm0644 "$gen/privacy-limits" /etc/security/limits.d/70-nu-core.conf
visudo -c
# Calamares and useradd should give new accounts a private home.
sed -Ei '/^[[:space:]]*(UMASK|HOME_MODE)[[:space:]]/d' /etc/login.defs
printf '\nUMASK 077\nHOME_MODE 0700\n' >>/etc/login.defs
# Capture the exact ruleset in a separate, networkless namespace. Never
# modify the running build machine's network namespace or primary host.
unshare --net -- sh -ec '/usr/sbin/nft -f /etc/nftables.conf; /usr/sbin/nft -js list table inet nu_filter' >"$gen/firewall.json"
test -s "$gen/firewall.json"
cd /
echo "$edition" >/etc/nu-edition
printf '#!/bin/sh\nexit 101\n' >/usr/sbin/policy-rc.d
chmod 755 /usr/sbin/policy-rc.d
mkdir -p /run/lock
: >/etc/apt/sources.list
if [ "$(cat "$gen/firmware")" = remove-firmware ]; then
    mapfile -t closed < <(dpkg-query -W -f='${Package} ${Section}\n' | awk '$2 ~ /^(non-free|contrib)/ {print $1}')
    if (( ${#closed[@]} )); then apt-get -y purge "${closed[@]}" > /tmp/nu-build/purge.log; fi
    if dpkg-query -W -f='${Package} ${Section}\n' | grep -E ' (non-free|contrib)'; then exit 31; fi
fi
# LibreOffice's XML registry has to match the suite. Debian Live's local
# changes can make ucf keep the previous release during a major upgrade.
lo=/etc/libreoffice/registry/main.xcd
provided=/usr/lib/libreoffice/share/.registry/main.xcd
if ! cmp -s "$provided" "$lo"; then
    cmp "$provided" "$lo.ucf-dist"
    install -m644 "$provided" "$lo"
    rm -f "$lo.ucf-dist"
fi
mkdir -p /tmp/office-smoke
chown nobody:nogroup /tmp/office-smoke
runuser -u nobody -- env HOME=/tmp/office-smoke timeout 80 /bin/bash -euc '
  cd "$HOME"
  echo "nu_ OS" >text.txt
  printf "one,two\n3,5\n" >values.csv
  libreoffice --version
  libreoffice --headless --convert-to odt text.txt
  libreoffice --headless --convert-to ods values.csv
  test -s text.odt && test -s values.ods
'
rm -rf /tmp/office-smoke
cd /tmp/nu-build
echo 'Installing nu_ Guard from authenticated inputs'
for account in nuav nudb nuget;do
    useradd --system -M -U -d /nonexistent -s /usr/sbin/nologin "$account"
done
install -Dm0644 guard-seed/cisco-talos.gpg /usr/share/nu-os/guard/cisco-talos.gpg
install -d -m0755 -o nudb -g nudb /var/lib/nu-definitions
install -m0644 -o nudb -g nudb guard-seed/*.cvd /var/lib/nu-definitions/
python3 -I /usr/lib/nu-os/guard/engine.py --seed /tmp/nu-build/guard-seed
python3 -I /usr/lib/nu-os/guard/engine.py --check
test -x /var/lib/nu-engine/current/sbin/clamd
test -x /var/lib/nu-engine/current/sbin/clamonacc
test -x /var/lib/nu-engine/current/bin/freshclam
install -Dm0644 /usr/share/common-licenses/GPL-2 /usr/share/doc/nu-os/guard/COPYING
echo 'ClamAV 1.4.7 LTS / selected binaries, no libclamunrar / Cisco Talos' > /usr/share/doc/nu-os/guard/NOTICE
update-mime-database /usr/share/mime
update-desktop-database /usr/share/applications
desktop-file-validate /usr/share/applications/nu*.desktop /etc/xdg/autostart/nu-guard-alerts.desktop
test -x /usr/bin/notify-send
test -x /usr/bin/touch
cd /
for script in /usr/local/bin/nu*; do bash -n "$script"; done
ln -sfn /usr/lib/nu-os/sdk /usr/share/doc/nu-os/sdk
ln -sfn /usr/lib/nu-os/studio/Programs /usr/share/doc/nu-os/Programs
ln -sfn /usr/lib/nu-os/studio/System /usr/share/doc/nu-os/System
chmod 644 /etc/nftables.conf
nft --check --file /etc/nftables.conf
while read -r action unit; do
    case "$action" in
      enable) systemctl enable "$unit" ;;
      disable) systemctl disable "$unit" 2>/dev/null || : ;;
      *) exit 62 ;;
    esac
done <"$gen/services-live"
# No provisioned accounts or host keys in the image.
passwd -l root
sed -i 's/^_PASSWORD=.*/_PASSWORD="!"/; s/^\([[:space:]]*\)_PASSWORD="8Ab05sVQ4LLps"/\1_PASSWORD="!"/' /usr/lib/live/config/0030-user-setup
grep -F '_PASSWORD="!"' /usr/lib/live/config/0030-user-setup
rm -f /var/lib/systemd/random-seed /var/lib/dbus/machine-id /etc/ssh/ssh_host_* /var/lib/NetworkManager/secret_key
: >/etc/machine-id
ln -s /etc/machine-id /var/lib/dbus/machine-id
if [ -f /etc/xdg/autostart/light-locker.desktop ]; then printf '\nHidden=true\n' >>/etc/xdg/autostart/light-locker.desktop; fi
# Use the Xfce screensaver for installed accounts. The live desktop is temporary.
mkdir -p /etc/live/config.conf.d
cat >/etc/live/config.conf.d/10-nu.conf <<'EOF'
LIVE_HOSTNAME="nu-live"
LIVE_USERNAME="nu"
LIVE_USER_FULLNAME="nu_ Live"
EOF
cat >/etc/os-release.nu <<'EOF'
PRETTY_NAME="nu_ OS 2.0 RC4 (Debian 13)"
NAME="nu_ OS"
ID=nu-os
ID_LIKE=debian
VERSION="2.0 RC4"
VERSION_ID="2.0"
VERSION_CODENAME=trixie
DEBIAN_VERSION_FULL=13.8
SUPPORT_URL="file:///usr/share/doc/nu-os/index.html"
EOF
mv -f /etc/os-release.nu /etc/os-release
printf 'nu_ OS 2.0 RC4   /   Debian 13\n' >/etc/issue.net
mkdir -p /usr/share/plymouth/themes/nu
cp -a /usr/share/plymouth/themes/spinner/. /usr/share/plymouth/themes/nu/
sed -e 's@^ImageDir=.*@ImageDir=/usr/share/plymouth/themes/nu@' \
    -e 's/^Name=Spinner/Name=nu_ OS/' -e 's/^WatermarkVerticalAlignment=.*/WatermarkVerticalAlignment=.43/' \
    -e 's/^VerticalAlignment=.*/VerticalAlignment=.65/' -e 's/^DialogVerticalAlignment=.*/DialogVerticalAlignment=.65/' \
    -e 's/Cantarell/nu_ Mono/g' /usr/share/plymouth/themes/spinner/spinner.plymouth >/usr/share/plymouth/themes/nu/nu.plymouth
chmod 755 /etc/initramfs-tools/hooks/zz-nu-brand
plymouth-set-default-theme nu
QT_QPA_PLATFORM=offscreen python3 -IB /tmp/nu-build/artwork.py
cp /usr/share/backgrounds/nu-grub.png /usr/share/grub/themes/nu/splash.png
cp /usr/share/backgrounds/selected_c.png /usr/share/grub/themes/nu/
update-alternatives --install /usr/share/images/desktop-base/desktop-background desktop-background /usr/share/backgrounds/nu-black.png 110 || :
# Debian's Xfce defaults refer directly to the wildcard backdrop.
for f in /usr/share/backgrounds/xfce/xfce-x.svg; do
  if test -f "$f"; then ln -sfn /usr/share/backgrounds/nu-black.png "$f"; fi
done
mkdir -p /usr/share/nu-os
install -m0644 "$gen/sources.list" /usr/share/nu-os/sources.list
install -m0644 "$gen/services-installed" /usr/share/nu-os/services-installed
install -m0644 "$gen/nu-trace.json" /usr/share/nu-os/nu-trace.json
cp /usr/share/nu-os/sources.list /etc/apt/sources.list
# Let Debian provision its signed fallback only on a fresh EFI path.
# Calamares otherwise copies GRUB directly, which Microsoft-enrolled firmware rejects.
sed -i 's/^installEFIFallback:.*/installEFIFallback: false/' /etc/calamares/modules/bootloader.conf
grep -qx 'installEFIFallback: false' /etc/calamares/modules/bootloader.conf
# Upstream's final unmount times out after 10 seconds, including on an
# otherwise healthy encrypted target under a software-emulated CPU.
install -Dm0644 /tmp/nu-build/finish_disk.py /usr/lib/calamares/modules/nu-finish/main.py
cat >/usr/lib/calamares/modules/nu-finish/module.desc <<'EOF'
---
type: "job"
name: "nu-finish"
interface: "python"
script: "main.py"
emergency: true
EOF
printf '%s\n' '---' 'emergency: true' >/etc/calamares/modules/nu-finish.conf
test "$(grep -c '^  - umount$' /etc/calamares/settings.conf)" = 1
sed -i -e 's/^  - umount$/  - nu-finish/' -e 's/^prompt-install:.*/prompt-install: true/' \
  -e 's/^disable-cancel-during-exec:.*/disable-cancel-during-exec: true/' /etc/calamares/settings.conf
grep -qx '  - nu-finish' /etc/calamares/settings.conf
grep -qx 'prompt-install: true' /etc/calamares/settings.conf
# Online sources are replaced with a local repository only for installation.
sed -i '/^RELEASE=.*/a : > "$CHROOT/etc/apt/sources.list"' /usr/share/calamares/helpers/calamares-sources-media
sed -i '/^RELEASE=.*/,$d' /usr/share/calamares/helpers/calamares-sources-final
cat >>/usr/share/calamares/helpers/calamares-sources-final <<'EOF'
set -eu
test -n "$CHROOT"
test -f "$CHROOT/etc/nu-edition"
cp "$CHROOT/usr/share/nu-os/sources.list" "$CHROOT/etc/apt/sources.list"
rm -f "$CHROOT/etc/apt/sources.list.d/debian-live-media.list"
# The private finish module belongs only to the live installer.
rm -f "$CHROOT/usr/lib/calamares/modules/nu-finish/main.py" "$CHROOT/usr/lib/calamares/modules/nu-finish/module.desc" "$CHROOT/etc/calamares/modules/nu-finish.conf"
chroot "$CHROOT" passwd -l root
# HOME_MODE applies to new accounts. Never change permissions of existing homes here.
chroot "$CHROOT" /usr/sbin/visudo -c
while read -r action unit; do
    test "$action" = enable
    chroot "$CHROOT" systemctl enable "$unit"
done <"$CHROOT/usr/share/nu-os/services-installed"
if [ -e "$CHROOT/var/lib/nu-os/fresh-esp" ]; then
    # Debian's setting keeps the additional removable path current on updates.
    echo 'grub-efi-amd64 grub2/force_efi_extra_removable boolean true' | chroot "$CHROOT" debconf-set-selections
    chroot "$CHROOT" grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=debian --uefi-secure-boot --no-nvram --force-extra-removable
    efi="$CHROOT/boot/efi/EFI"
    cmp "$efi/debian/shimx64.efi" "$efi/BOOT/BOOTX64.EFI"
    cmp "$efi/debian/grubx64.efi" "$efi/BOOT/grubx64.efi"
    mv "$CHROOT/var/lib/nu-os/fresh-esp" "$CHROOT/var/lib/nu-os/fallback-installed"
fi
EOF
# Record the state of the ESP before any package or bootloader installation.
sed -i '/^RELEASE=.*/a if [ -d /sys/firmware/efi/efivars ] && mountpoint -q "$CHROOT/boot/efi" && [ ! -e "$CHROOT/boot/efi/EFI/BOOT/BOOTX64.EFI" ] && [ ! -e "$CHROOT/boot/efi/EFI/BOOT/grubx64.efi" ] && [ ! -e "$CHROOT/boot/efi/EFI/BOOT/mmx64.efi" ]; then mkdir -p "$CHROOT/var/lib/nu-os"; touch "$CHROOT/var/lib/nu-os/fresh-esp"; fi' /usr/share/calamares/helpers/calamares-sources-media
# Ensure the normal Debian UEFI boot path can use shim with a signed kernel.
sed -i -e 's/apt-get -y install grub-efi$/apt-get -y install grub-efi grub-efi-amd64-signed shim-signed/' \
       -e '/^# Re-enable os-prober:/,+1d' /usr/share/calamares/helpers/calamares-bootloader-config
cat >/usr/share/applications/calamares-install-debian.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Install nu_ OS
Comment=Install on a disk with Calamares
Icon=nu-os
Exec=/usr/bin/calamares-install-debian
Categories=System;
Terminal=false
EOF
for helper in /usr/share/calamares/helpers/calamares-{sources-media,sources-final,bootloader-config}; do sh -n "$helper"; done
# Avoid a stale launcher on the installed desktop and a redundant preload script.
printf '\nHidden=true\n' >>/etc/xdg/autostart/calamares-desktop-icon.desktop
# The distribution's own dpkg configuration keeps /etc/os-release under local control.
rm -f /usr/sbin/policy-rc.d
apt-get clean
find /var/lib/apt/lists -maxdepth 1 -type f -delete
rm -f /var/log/apt/*.log /var/log/dpkg.log /var/log/alternatives.log /var/log/fontconfig.log
ls -ld /boot/* /usr/bin/nu* || :
echo 'Preparing live initramfs'
mkinitramfs -o /boot/initrd.img-$kernel "$kernel" > /tmp/nu-build/init.log 2>&1 || { tail -30 /tmp/nu-build/init.log; exit 1; }
ln -sfn boot/initrd.img-$kernel /initrd.img
ln -sfn boot/vmlinuz-$kernel /vmlinuz
lsinitramfs /boot/initrd.img-$kernel > /tmp/nu-build/init-files
grep -E 'scripts/live$|nu/watermark.png|scripts/local-top/cryptroot' /tmp/nu-build/init-files
unmkinitramfs /boot/initrd.img-$kernel /tmp/nu-build/unpacked
mark=$(find /tmp/nu-build/unpacked -name watermark.png -path '*/themes/nu/*' -print -quit)
cmp /usr/share/plymouth/themes/nu/watermark.png "$mark"
cmp "$font" "$(find /tmp/nu-build/unpacked -name NuMono-Regular.ttf -print -quit)"
rm -rf /tmp/nu-build/unpacked
sbverify --list /boot/vmlinuz-$kernel
echo 'Package verification'
if find /etc /usr/local /usr/lib/nu-os -xdev \( -type f -o -type d \) -perm -0002 -print -quit |grep -q .; then
    find /etc /usr/local /usr/lib/nu-os -xdev \( -type f -o -type d \) -perm -0002 -print
    exit 37
fi
echo 'No world-writable files or directories under /etc, /usr/local or /usr/lib/nu-os'
dpkg --audit
apt-get check
# Calamares uses hwclock in the installed root even when the network is down.
test "$(dpkg-query -W -f='${Status}' util-linux-extra)" = 'install ok installed'
test -x /usr/sbin/hwclock
/usr/sbin/hwclock --version
nu_ demo
# Test the reference VM inside the chroot. Check the namespace sandbox after boot.
runuser -u nobody -- /usr/local/bin/nu_ reference /usr/lib/nu-os/studio/Programs/Signal.nu
# Record the final installed payload and its intended modes. This local
# consistency list supplements the separate externally pinned ISO digest.
install -m0644 "$gen/firewall.json" /usr/share/nu-os/firewall.json
python3 -IB /tmp/nu-build/attest.py
echo 'nu_ OS prepared'
