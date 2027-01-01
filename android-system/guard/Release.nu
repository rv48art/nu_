# Android and browser comparisons in Guard.
# 0 no comparison, 1 below the reference, 2 same, 3 higher, 4 saved reference only.
# @input known
push 0
jz unknown
# @input behind
push 0
jz current
push 1
print
halt
current:
# @input live
push 0
jz reference
# @input same
push 0
jz higher
push 2
print
halt
higher:
push 3
print
halt
reference:
push 4
print
halt
unknown:
push 0
print
halt
