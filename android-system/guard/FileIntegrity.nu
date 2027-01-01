# nu_ Guard / OS package integrity
# 0 is unreadable, 1 matches and 2 means the file differs.
# @input readable
push 0
jz missing
# @input exact_size
push 0
jz changed
# @input full_read
push 0
jz missing
# @input exact_hash
push 0
jz changed
push 1
print
halt
changed:
push 2
print
halt
missing:
push 0
print
halt
