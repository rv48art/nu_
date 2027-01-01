# A counter that stops at the daily goal.
# @slot count 0
# @slot action 1
# @slot step 2
# @slot goal 3
load @action
jz reset
load @count
load @action
load @step
mul
add
push 0
load @goal
clamp
store @count
jump draw
reset:
push 0
store @count
draw:
load @count
print
load @count
load @goal
eq
print
halt
