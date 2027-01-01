#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The installation phase validates the changed package and its systemd files.
# Require the complete nu_ verifier in the separate read-only boot, where
# the desktop's sandbox and both offline model checks run as well.
test "$(dpkg-query -W -f='${Version}' nu-os-desktop)" = '2.1~rc4-1'
test "$(dpkg-query -W -f='${Version}' nu-auku-data)" = '2.1~rc1-1'
test -x /usr/bin/python3
printf '%s\n' '557160b333eaae6a861b6e552db59ad6293e8242cc6d294965d5746a86fc459b  /usr/lib/systemd/system/nu-guard-engine.service' \
              '030ecb6c779fa82de259d214717005a912289c628ca4d5cfdc9ee133e5afdb26  /usr/lib/systemd/system/nu-guard-engine.timer' | sha256sum --strict -c -
grep -Fx 'ConditionFileIsExecutable=/usr/bin/python3' /usr/lib/systemd/system/nu-guard-engine.service
dpkg --verify nu-os-desktop > /run/nu/debian-verify.txt 2>&1 || { cat /run/nu/debian-verify.txt; exit 28; }
test ! -s /run/nu/debian-verify.txt
echo NU-PI-NEW-SERVICE-VERIFIED
