# Intro and wait animation. Frame index and stage enter from the renderer.
# @input intro
push 1
jz waiting
# @input index
push 35
store 0
load 0
push 4
lt
jz second
push "n"
jump intro_end
second:
load 0
push 8
lt
jz cursor
push "nu"
jump intro_end
cursor:
load 0
push 15
lt
jz first_o
push "nu_"
jump intro_end
first_o:
load 0
push 18
lt
jz full
push "nu_ O"
jump intro_end
full:
push "nu_ OS"
intro_end:
print
load 0
print
halt
waiting:
push "nu_ OS"
print
# @input tick
push 0
push 36
add
print
halt
