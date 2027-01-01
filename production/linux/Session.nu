# A live session owns one read-only install disc. No shared path or writable disk.
# @input hardware
push 0
jz open
push "Hardware"
print
jump firmware
open:
push "Open"
print
firmware:
# @input secure
push 1
jz fast
push "Secure"
print
jump ram
fast:
# @input uefi
push 0
jz bios
push "UEFI"
print
jump ram
bios:
push "BIOS"
print
ram:
# @input light
push 1
jz full
push 3072
print
jump link
full:
push 4096
print
link:
# @input online
push 0
jz offline
push "user,model=virtio-net-pci"
print
jump audio
offline:
push "none"
print
audio:
# @input muted
push 0
jz audible
push "none"
print
halt
audible:
push "dsound"
print
halt
