# nu_ OS   /   release policy evaluated against the actual image reports
# Empty inputs fail closed so the Studio preview cannot approve an image.
# @input edition
push "Open"
store 0
# @input packages
push 0
store 1
# @input firmware
push 0
store 2
# @input foreign
push 0
store 3
# @input programs
push 0
store 4
# @input mismatch
push 0
store 5
# @input bios
push 0
store 6
# @input uefi
push 0
store 7
# @input hybrid
push 0
store 8
# @input verified
push 0
store 9

load 1
push 1000
ge
jz packages
load 3
push 0
eq
jz foreign
load 0
push "Open"
text_equal
jz hardware
load 2
push 0
eq
jz firmware
jump trace

hardware:
load 0
push "Hardware"
text_equal
jz edition
load 2
push 0
gt
jz firmware

trace:
load 4
push 13
eq
jz programs
load 5
push 0
eq
jz programs
load 6
load 7
mul
load 8
mul
push 1
eq
jz boot
load 9
push 1
eq
jz digest
push "Accept "
load 0
add
print
halt

packages:
push "Incomplete package inventory"
print
halt
foreign:
push "Unexpected package section"
print
halt
firmware:
push "Firmware does not match edition"
print
halt
edition:
push "Unknown edition"
print
halt
programs:
push "OS program trace incomplete"
print
halt
boot:
push "Incomplete hybrid boot records"
print
halt
digest:
push "Image checksum mismatch"
print
halt
