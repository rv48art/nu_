# File details. Select the info mode in the builder.
# @slot event 0
# @slot family 2
# @slot format 3
# @slot size 4
# @slot sha256 5
# @slot name 6
load @event
push 2
eq
jz done
load @name
print
push "Format"
print
load @format
print
push "Family"
print
load @family
print
push "Bytes"
print
load @size
print
push "SHA-256"
print
load @sha256
print
done:
halt
