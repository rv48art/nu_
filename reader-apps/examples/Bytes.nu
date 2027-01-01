# Inspect the first byte of a file and count the 128-byte chunks.
# @slot event 0
# @slot index 1
# @slot size 4
# @slot width 7
# @slot first 9
# @slot sample 512
# @slot total 513
# @slot last_width 514
load @event
jz start
load @event
push 1
eq
jz report
load @index
push 1
eq
jz addwidth
load @first
store @sample
addwidth:
load @width
store @last_width
load @total
load @width
add
store @total
halt
start:
push 0
store @total
push 0
store @last_width
halt
report:
push "Bytes"
print
load @total
print
push "Blocks"
print
load @index
print
push "Last block size"
print
load @last_width
print
load @total
jz done
push "First byte"
print
load @sample
print
done:
halt
