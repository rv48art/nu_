# nu_ OS   /   wallpaper geometry
# Draw one band or up to twelve bands within the VM limits.
# @input first
push 0
store 0
# @input count
push 1
push 1
push 12
clamp
load 0
add
push 168
min2
store 1
push 6.283185307179586
store 2

band:
load 0
load 1
lt
jz done
load 0
push 168
true_div
load 2
mul
store 3
push 35
load 3
cos
mul
print
push 0
store 4

sample:
load 4
push 120
true_div
load 2
mul
store 5

# Radius changes with both the sample and the band.
push 285
push 77
push 3
load 5
mul
load 3
add
cos
mul
add
push 31
push 2
load 5
mul
load 3
sub
sin
mul
add
store 6

# x and y values for the desktop painter
load 6
load 5
cos
mul
push 1.13
mul
print
load 6
load 5
sin
mul
push 0.83
mul
push 58
push 2
load 5
mul
load 3
add
sin
mul
add
print
load 4
push 1
add
store 4
load 4
push 121
lt
jz advance
jump sample

advance:
load 0
push 1
add
store 0
jump band
done:
halt
