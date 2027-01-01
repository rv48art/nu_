# Count down from five
push 5
store 0
orbit:
load 0
print
load 0
push 1
sub
store 0
load 0
jz done
jump orbit
done:
halt
