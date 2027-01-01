# nu_ Guard / Android default network for this app
# 0 unknown, 1 offline, 2 no VPN, 3 VPN without validation, 4 validated VPN
# Neither validation nor transport proves full routing, DNS or encryption.
# @input observed
push 0
jz unknown
# @input network
push 0
jz offline
# @input vpn
push 0
jz direct
# @input validated
push 0
jz unconfirmed
push 4
print
halt

unknown:
push 0
print
halt

offline:
push 1
print
halt

direct:
push 2
print
halt

unconfirmed:
push 3
print
halt
