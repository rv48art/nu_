#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The Windows build helper supplies a completely new *file* on the development disk or approved Linux scratch
# as a fifth virtio device. No controller, host disk or host share is attached.
set -Eeuo pipefail
test -f /nu-builder && test "$PWD" = /run/nu
test "$(id -u)" = 0 && test "$(uname -m)" = x86_64
test ! -e /sys/class/net/eth0 && test ! -e /run/systemd/system
test "$(cat /sys/block/vda/serial)" = NU-RETURN
test "$(cat /sys/block/vdb/serial)" = NU-SOURCES
test "$(cat /sys/block/vdc/serial)" = NU-ORIGINAL
test "$(cat /sys/block/vdc/ro)" = 1
test "$(cat /sys/block/vdd/serial)" = NU-FINAL-ISO
test "$(cat /sys/block/vde/serial)" = NU-BUILD-TEMP
test "$(cat /sys/block/vde/ro)" = 0
test ! -e /sys/block/vdf
test -b /dev/vde && test ! -L /dev/vde && test ! -e /dev/vde1
test "$(lsblk --noheadings --nodeps --output TYPE /dev/vde)" = disk
test "$(wc -l </proc/swaps)" = 1
temp_size="$(blockdev --getsize64 /dev/vde)"
extra_mb="$((temp_size/1048576))"
test "$((temp_size%134217728))" = 0
test "$extra_mb" -ge 512 && test "$extra_mb" -le 2304
test "$(blockdev --getsize64 /dev/vdc)" -gt 5000000000
# Reject any nonzero byte, partition or previous filesystem.
cmp -n "$temp_size" /dev/vde /dev/zero
mkswap --label NU-VM-TEMP /dev/vde
swapon /dev/vde
awk '$1=="/dev/vde" && $2=="partition" && $3>0 {yes=1} END{exit !yes}' /proc/swaps
total_kb="$(awk '/^(MemTotal|SwapTotal):/ {s+=$2} END {print s}' /proc/meminfo)"
test "$total_kb" -ge 6100000
echo NU-ISO-LOCAL-MIB "$extra_mb"
