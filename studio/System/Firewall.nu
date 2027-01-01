# nu_ OS   /   dual-stack desktop firewall
# @input dhcp
push 1
store 0
push "#!/usr/sbin/nft -f"
print
push "# A desktop host. Leave unrelated tables alone when reloading this file."
print
push "table inet nu_filter"
print
push "flush table inet nu_filter"
print
push "table inet nu_filter {"
print
push "input"
push "drop"
call chain
push "    iifname \"lo\" accept"
print
push "    ct state invalid drop"
print
push "    ct state established,related accept"
print
push "    ip protocol icmp icmp type { destination-unreachable, time-exceeded, parameter-problem } accept"
print
push "    meta l4proto ipv6-icmp accept"
print
load 0
jz end_input
push "    udp sport 67 udp dport 68 accept"
print
push "    ip6 saddr fe80::/10 udp sport 547 udp dport 546 accept"
print
end_input:
push "    counter drop"
print
push "  }"
print
push "forward"
push "drop"
call chain
push "  }"
print
push "output"
push "accept"
call chain
push "  }"
print
push "}"
print
halt

chain:
store 1
store 0
push "  chain "
load 0
add
push " {"
add
print
push "    type filter hook "
load 0
add
push " priority filter; policy "
add
load 1
add
push ";"
add
print
ret
