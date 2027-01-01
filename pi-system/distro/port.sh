#!/bin/bash
set -Eeuo pipefail
test "$PWD" = /run/nu
test ! -e /sys/class/net/eth0
test ! -e /sys/block/vdc
test "$(cat /sys/block/vda/serial)" = NU-RETURN
test "$(cat /sys/block/vda/ro)" = 0
test "$(cat /sys/block/vdb/serial)" = NU-SOURCES
test "$(cat /sys/block/vdb/ro)" = 1
modprobe virtio_console
port=
shopt -s nullglob
for round in {1..100}; do
    for target_path in /sys/class/virtio-ports/vport*/name /sys/class/virtio_ports/vport*/name;do
        test "$(cat "$target_path")" = nu.iso || continue
        test -z "$port"
        port="/dev/$(basename "$(dirname "$target_path")")"
    done
    test -n "$port" && break
    sleep .1
done
if test -z "$port" || ! test -c "$port" || test -L "$port";then
    ls -la /sys/class/virt* /dev/vport* /sys/bus/virtio/devices || true
    lsmod | grep -E 'virt|console' || true
    dmesg | grep -E 'virt|console' | tail -20 || true
    exit 42
fi
echo NU-MEDIA-WRITER-READY "$port"

python3 -IBS -c 'import sys; sys.stdout.buffer.write(bytes(range(256))*32768)' | python3 -IBSu emit.py --probe
tar -cf /dev/vda Written.json
echo NU-PORT-TEST-PASS
