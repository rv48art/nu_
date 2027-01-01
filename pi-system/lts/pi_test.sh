#!/bin/bash
set -Eeuo pipefail
cd /run/nu
sha256sum --quiet -c Input.sha256
test "$(dpkg --print-architecture)" = arm64
test "$(cat /etc/machine-id)" = uninitialized
test ! -e /run/systemd/system
nu_ verify
nu_ run /usr/lib/nu-os/studio/Programs/Signal.nu
. ./accept.sh
python3 -ISBu candidate.py
user python3 -IBu check.py
test -z "$(dpkg -V nu-os-desktop nu-auku-data)"
cd /tmp/qa
test "$(find . -maxdepth 1 -name '*.png' | wc -l)" = 14
cp /tmp/guard-status.json Guard.json
tar -cf /dev/vdc Guard.json *.png
echo NU-PI-VIEWS-GUARD-PASS
