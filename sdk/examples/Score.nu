# nu_ keeps score through a series of button presses.
# The first input is 0 for reset, 1 for score. The second is the change.
# @slot action 0
# @slot points 1
# @slot score 512
load @action
jz reset
load @score
load @points
add
store @score
jump show
reset:
push 0
store @score
show:
load @score
print
halt
