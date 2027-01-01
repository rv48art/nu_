#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Guest only. QEMU attaches new, bounded test files and releases them on exit.
# No host volume or existing guest disk is eligible for temporary paging.
set -Eeuo pipefail
test -f /nu-builder
test "$(id -u)" = 0
test "$(uname -m)" = x86_64
test "$PWD" = /run/nu
test ! -e /sys/class/net/eth0
test ! -e /run/systemd/system
test "$(cat /sys/block/vda/serial)" = NU-RETURN
test "$(cat /sys/block/vdb/serial)" = NU-SOURCES
test "$(cat /sys/block/vdb/ro)" = 1
test "$(cat /sys/block/vdc/ro)" = 1
test "$(cat /sys/block/vdd/serial)" = NU-BUILD-TEMP
test "$(cat /sys/block/vdd/ro)" = 0
test -b /dev/vdd && test ! -L /dev/vdd
test ! -e /sys/block/vdf && test ! -e /dev/vdd1
test "$(wc -l </proc/swaps)" = 1
size="$(blockdev --getsize64 /dev/vdd)"
test "$((size%134217728))" = 0
one="$((size/1048576))"
two=0
test "$one" -ge 128
if test -e /sys/block/vde;then
    test -b /dev/vde && test ! -L /dev/vde && test ! -e /dev/vde1
    test "$(cat /sys/block/vde/serial)" = NU-LINUX-TEMP
    test "$(cat /sys/block/vde/ro)" = 0
    test "$(lsblk --noheadings --nodeps --output TYPE /dev/vde)" = disk
    more="$(blockdev --getsize64 /dev/vde)"
    test "$((more%134217728))" = 0
    two="$((more/1048576))"
    test "$two" -ge 128
fi
extra="$((one+two))"
case "$(cat /sys/block/vdc/serial)" in
 NU-TEST-SOURCE)
    test "$one" = 128
    test "$two" = 0 || test "$two" = 128
    test "$(blockdev --getsize64 /dev/vdc)" = 1048576
    ;;
 NU-ORIGINAL)
    test "$extra" -ge 768 && test "$extra" -le 3840
    test "$(blockdev --getsize64 /dev/vdc)" -gt 5000000000
    ;;
 *) exit 61 ;;
esac
test "$(lsblk --noheadings --nodeps --output TYPE /dev/vdd)" = disk
# A full zero check rejects a disk that has ever been formatted or used.
cmp -n "$size" /dev/vdd /dev/zero
if test "$two" -gt 0;then cmp -n "$more" /dev/vde /dev/zero;fi
mkswap --label NU-VM-TEMP /dev/vdd
swapon /dev/vdd
awk '$1=="/dev/vdd" && $2=="partition" && $3>0 {yes=1} END{exit !yes}' /proc/swaps
if test "$two" -gt 0;then
    mkswap --label NU-VM-SECOND /dev/vde
    swapon /dev/vde
    awk '$1=="/dev/vde" && $2=="partition" && $3>0 {yes=1} END{exit !yes}' /proc/swaps
fi
echo NU-BUILD-DEVICES "$one" "$two"
echo NU-BUILD-SCRATCH-READY "$extra"
if test "$extra" -ge 768;then
    total="$(awk '/^(MemTotal|SwapTotal):/ {s+=$2} END {print s}' /proc/meminfo)"
    test "$total" -ge 9600000
fi
