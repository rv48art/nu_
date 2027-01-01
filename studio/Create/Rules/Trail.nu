# Move one tile, collect the light and open the exit.
# 0 floor   1 wall   2 light   3 exit   4 start
# @slot tile 0
# @slot lights 1
# @slot total 2
# @slot turns 3
# @slot pass 8
# @slot goal 9
push 0
store @goal
load @tile
push 1
ne
store @pass
load @tile
push 2
eq
jz exit
load @lights
push 1
add
store @lights
exit:
load @tile
push 3
eq
jz finish
load @lights
load @total
ge
store @pass
load @pass
store @goal
finish:
load @pass
print
load @lights
print
load @goal
print
load @turns
load @pass
add
print
halt
