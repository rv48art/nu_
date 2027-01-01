# nu_ Guard / manual archive checks
# Require external power AND Android charging/full status.
# Battery reserve and temperature still apply on a powered phone.
# 0 wait for power, 1 allow, 2 reserve too low, 3 too hot.
# @input plugged
push 0
jz wait_power
# @input charging
push 0
jz wait_power
# @input percent
push -1
push 25
ge
jz low
# @input temperature
push 400
push 400
lt
jz cool_down
push 1
print
halt

wait_power:
push 0
print
halt

low:
push 2
print
halt

cool_down:
push 3
print
halt
