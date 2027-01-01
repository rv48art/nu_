# nu_ Guard / Android Emulator edition
# The Android adapter visits visible launcher packages and rejects duplicate IDs.
# Exclude Guard itself. Review regular installations, preloads from the nu_
# product directory and updates to built-in apps. Leave core Android to the OS.
# @input self_app
push 0
jz other
push 0
print
halt

other:
# @input system
push 1
jz scan
# @input included
push 0
jz replacement
jump scan

replacement:
# @input updated
push 0
jz skip
scan:
push 1
print
halt
skip:
push 0
print
halt
