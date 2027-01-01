# Shape a signal
push 7
arc:relu-square
print

# Measure three samples
push 4
push 8
push 12
array 3
ring:mean-relu
print
halt
