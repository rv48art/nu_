# nu_ OS   /   Offline build
# Choose All, Open or Hardware.
# @input edition
push "All"
store 0
# @input threads
push 6
store 1
# @input memory
push 4352
store 2

load 0
push "Open"
text_equal
load 0
push "All"
text_equal
add
store 3
load 0
push "Hardware"
text_equal
load 0
push "All"
text_equal
add
store 4
load 3
load 4
add
jz invalid

# Reserve one CPU for Windows.
load 1
push 1
sub
push 1
push 6
clamp
print
load 2
push 4096
push 6144
clamp
print

push "verify-inputs"
print
push "prepare-base"
print
push "test-language"
print
load 3
jz hardware
push "Open"
call image
hardware:
load 4
jz package
push "Hardware"
call image
package:
push "package-vm"
print
push "verify-bundle"
print
halt

image:
store 0
push "assemble "
load 0
add
print
push "audit "
load 0
add
print
ret

invalid:
push "Unknown edition"
print
halt
