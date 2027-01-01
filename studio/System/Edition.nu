# nu_ OS   /   edition, kernel, firmware and update sources
# @input edition
push "Open"
store 0
push "main"
store 1
load 0
push "Open"
text_equal
jz hardware
push "remove-firmware"
print
jump release
hardware:
load 0
push "Hardware"
text_equal
jz invalid
load 1
push " non-free-firmware"
add
store 1
push "keep-firmware"
print

release:
push "6.12.122+deb13-amd64"
print
push "nu_OS_2.1-RC4_"
load 0
add
push "_amd64.iso"
add
print
push "nu_ OS 2.1 RC4 "
load 0
add
push " amd64 / Debian 13.8"
add
print

push "debian trixie "
push "debian trixie-updates "
push "debian-security trixie-security "
array 3
store 2
push 0
store 3
next:
push "deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://deb.debian.org/"
load 2
load 3
index
add
load 1
add
print
load 3
push 1
add
store 3
load 3
load 2
len
lt
jz done
jump next
done:
halt

invalid:
push "Unknown edition"
print
halt
