#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Disposable isolated acceptance test only. Both endpoints stay on loopback.
set -Eeuo pipefail
test "${NU_TEST_RAMDISK:-}" = yes
test ! -e /run/netns/nu-client
test ! -e /run/netns/nu-peer
umask 077
keys=$(mktemp -d /run/wg-test.XXXXXX)
clean_up(){
    ip netns del nu-client 2>/dev/null || true
    ip netns del nu-peer 2>/dev/null || true
    ip link del nu-test0 2>/dev/null || true
    ip link del nu-test1 2>/dev/null || true
    rm -f "$keys/client" "$keys/peer"
    rmdir "$keys"
}
trap clean_up EXIT
wg genkey > "$keys/client"
wg genkey > "$keys/peer"
client=$(wg pubkey < "$keys/client")
peer=$(wg pubkey < "$keys/peer")
ip netns add nu-client
ip netns add nu-peer
# UDP sockets remain in the creation namespace. The inner networks have no
# other devices, no public route, no DNS and no way to reach the Internet.
ip link add nu-test0 type wireguard
ip link add nu-test1 type wireguard
ip link set nu-test0 netns nu-client
ip link set nu-test1 netns nu-peer
ip -n nu-client addr add 192.0.2.1/30 dev nu-test0
ip -n nu-peer addr add 192.0.2.2/30 dev nu-test1
ip netns exec nu-client wg set nu-test0 listen-port 51111 private-key "$keys/client" peer "$peer" endpoint 127.0.0.1:51112 allowed-ips 192.0.2.2/32
ip netns exec nu-peer wg set nu-test1 listen-port 51112 private-key "$keys/peer" peer "$client" endpoint 127.0.0.1:51111 allowed-ips 192.0.2.1/32
ip -n nu-client link set up dev nu-test0
ip -n nu-peer link set up dev nu-test1
ip netns exec nu-client ping -q -c 3 -i .2 -W 2 192.0.2.2 | grep ' 0% packet loss'
ip netns exec nu-peer ping -q -c 3 -i .2 -W 2 192.0.2.1 | grep ' 0% packet loss'
test "$(ip netns exec nu-client wg show nu-test0 latest-handshakes | cut -f2)" -gt 0
test "$(ip netns exec nu-peer wg show nu-test1 latest-handshakes | cut -f2)" -gt 0
test -z "$(ip -n nu-client route show default)"
ip -n nu-peer link set down dev nu-test1
if ip netns exec nu-client ping -q -c 1 -W 1 192.0.2.2 >/dev/null;then echo "Tunnel-down test failed";exit 1;fi
echo 'PASS WireGuard handshake, bidirectional packets, isolated routes and peer shutdown'
