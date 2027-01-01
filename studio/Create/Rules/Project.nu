# Validate the canvas bounds and limit the number of layers.
# @slot layers 0
# @slot width 1
# @slot height 2
load @layers
push 256
lt
load @width
push 32
push 4096
clamp
load @width
eq
mul
load @height
push 32
push 4096
clamp
load @height
eq
mul
print
halt
