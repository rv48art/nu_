# Show the file name, type, original byte count and hash.
# Count the input records and their payload bytes.
# @slot event 0
# @slot index 1
# @slot family 2
# @slot type 3
# @slot size 4
# @slot digest 5
# @slot name 6
# @slot width 7
# @slot line 8
# @slot total 512
load @event
jz begin
load @event
push 1
sub
jz record
load @index
print
load @total
print
halt
begin:
load @name
print
load @type
print
load @size
print
load @digest
print
push 0
store @total
halt
record:
load @total
load @width
add
store @total
halt
