# nu_ OS / Auku topic ranking
# Excerpt votes are bounded. A model preference cannot rescue a weak match.
# The title bonus needs an exact topic and enough informative text.
# @input excerpt
push 0
store 0
load 0
push 0
gt
jz ignore
load 0
push 4
le
jz ignore
# @input percent
push 0
store 1
load 1
push 40
ge
jz ignore
load 1
push 100
le
jz ignore
load 1
push 70
ge
jz body
load 0
push 3
add
store 0

body:
# @input detail
push 0
jz show
load 0
push 2
add
store 0
# @input reference
push 0
jz heading
load 0
push 5
add
store 0

heading:
# @input exact
push 0
jz show
load 0
push 10
add
store 0

show:
load 0
print
halt

ignore:
push 0
print
halt
