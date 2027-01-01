#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -Eeuo pipefail
export LC_ALL=C.UTF-8
cd /nu
root=/nu/rootfs
g=/nu/in/guest
res="$root/usr/share/nu"
sdk="$root/usr/lib/nu"
target=/nu/target/usr/lib/riscv64-linux-gnu
lib="$root/usr/lib/riscv64-linux-gnu"
mkdir -p "$sdk" "$lib" "$root/usr/bin" "$root/usr/share/doc" "$res"/{fonts,programs} "$root/dev/pts"
ln -sfn usr/lib "$root/lib"
ln -sfn usr/lib "$root/lib64"
ln -sfn riscv64-linux-gnu/ld-linux-riscv64-lp64d.so.1 "$root/usr/lib/ld-linux-riscv64-lp64d.so.1"
for glob in 'ld-linux-riscv64-lp64d.so.1' 'libc.so.*' 'libm.so.*' 'libz.so.*' 'libexpat.so.*' 'libgcc_s.so.*' 'libpthread.so.*' 'libdl.so.*' 'libutil.so.*' 'librt.so.*' 'libbz2.so.*' 'liblzma.so.*' 'libmpdec.so.*' 'libffi.so.*' 'libreadline.so.*' 'libtinfo.so.*' 'libncursesw.so.*' 'libcrypto.so.*' 'libssl.so.*' 'libzstd.so.*' 'libuuid.so.*';do
 cp -a "$target"/$glob "$lib/"
done
cp -a target/usr/lib/python3.13 "$root/usr/lib/"
# Keep the Python TLS module and Debian trust roots.
find "$root/usr/lib/python3.13/lib-dynload" -maxdepth 1 -type f \( -name '_dbm*.so' -o -name '_sqlite*.so' \) -delete
install -m755 target/usr/bin/python3.13 "$root/usr/bin/python3.13"
ln -sfn python3.13 "$root/usr/bin/python3"
ln -sfn /usr/bin/python3.13 "$root/bin/python3"
cp -r target/usr/share/doc/. "$root/usr/share/doc/"
install -m644 in/sdk/fonts/NuRound-{Regular,SemiBold,Bold}.ttf in/sdk/fonts/NuMono-Regular.ttf in/sdk/fonts/OFL.txt "$res/fonts/"
install -m644 in/sdk/*.py "$sdk/"
install -m644 in/programs/* "$res/programs/"
install -m755 "$g/nu_" "$root/bin/nu_"
install -m644 "$g/cli.py" "$sdk/cli.py"
cc=(riscv64-linux-gnu-gcc -static -O2 -Wall -Wextra -Wformat -Werror=format-security -D_FORTIFY_SOURCE=3 -fstack-protector-strong -ffunction-sections -fdata-sections -fno-ident -ffile-prefix-map=/nu=nu -Wl,-z,noexecstack,-z,relro,-z,now,--gc-sections -s)
"${cc[@]}" -I/nu/target/usr/include -I"$target"/../../include/riscv64-linux-gnu -I/nu/in/sdk "$g/events.c" -L"$target" -o "$sdk/native" -lcrypto -lzstd -lbrotlidec -lbrotlienc -lbrotlicommon -lz -ldl -lpthread -lm
ln -sfn /usr/lib/nu/native "$root/bin/nu-native"
"${cc[@]}" -Werror -I/nu/in/sdk "$g/quick.c" -o "$sdk/quick"
 "${cc[@]}" "$g/init.c" -o "$root/init"
 "${cc[@]}" -I/nu/target/usr/include/freetype2 -I/nu/target/usr/include -I/nu/target/usr/include/riscv64-linux-gnu "$g/ui.c" -L"$target" -o "$root/sbin/nu-home" -lfreetype -lpng16 -lz -lbz2 -lbrotlidec -lbrotlicommon -lm
# The phone emulates a single RV64 CPU. Avoid compiling stdlib sources and
# parsing every CA on every request. Both caches live in read-only SquashFS.
python3.13 -ISB -m compileall -q -f --invalidation-mode unchecked-hash -s "$root" -p / "$root/usr/lib/python3.13"
mkdir -p "$root/etc/ssl/roots"
awk -v prefix="$root/etc/ssl/roots/" '/BEGIN CERTIFICATE/{n+=1;out=sprintf("%s%d.pem",prefix,n)} out{print >out} /END CERTIFICATE/{close(out);out=""} END{if(n<50)exit 1}' "$root/etc/ssl/certs/ca-certificates.crt"
openssl rehash "$root/etc/ssl/roots"
test -n "$(find "$root/etc/ssl/roots" -type l -name '*.0' -print -quit)"
install -m755 "$g/web.py" "$root/bin/web"
install -m755 "$g/guard" "$root/bin/guard"
(cd "$root" && sha256sum init sbin/nu-home bin/busybox bin/nu_ bin/web bin/guard usr/bin/python3.13 usr/lib/nu/{native,quick} usr/share/nu/programs/*.nub etc/ssl/certs/ca-certificates.crt >etc/guard.sha256)
du -sh "$root"
