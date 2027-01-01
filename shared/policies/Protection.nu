# nu_ OS / Guard shield policy 1.0
# Results 0 current, 1 update or clock warning, 2 paused,
# 3 detection needs review, 4 incomplete coverage.
# @input alert
push 0
jz definitions
push 3
print
halt

definitions:
# @input feed_ok
push 1
jz update
# @input engine_ok
push 1
jz update
# @input automatic
push 1
jz paused
# @input partial
push 0
jz ready
push 4
print
halt

update:
push 1
print
halt

paused:
push 2
print
halt

ready:
push 0
print
halt
