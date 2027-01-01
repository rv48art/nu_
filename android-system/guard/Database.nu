# A local CVD needs verification. A FreshClam CLD is reported separately.
# Zero means stop. One, two and three select bounded waits. Four reports a CLD.
# @input exclusive
push 0
jz missing
# @input cld
push 0
jz size
push 4
print
halt
size:
# @input large
push 0
jz normal
push 3
print
halt
normal:
# @input medium
push 0
jz small
push 2
print
halt
small:
push 1
print
halt
missing:
push 0
print
halt
