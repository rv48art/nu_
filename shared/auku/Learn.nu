# SPDX-License-Identifier: GPL-3.0-or-later
# auku_ · Learn.nu
# A four-class softmax model for the response style in each topic.
# Event 0 predicts, event 1 learns from a chosen class, event 2
# learns from a negative vote on the displayed class.
# Slots 1..4 = current weights, slot 5 = voted style (0..3).
# Learn rate is editable. Clipping keeps the scores finite.
push 0.68
store 10
load 1
load 2
load 3
load 4
array 4
softmax
store 11
load 0
jz predict
load 0
push 2
eq
jz adjust
load 10
push -1
mul
store 10
adjust:
# Cross-entropy update. Δwᵢ = rate * (labelᵢ - probabilityᵢ).
load 1
push 0.97
mul
load 5
push 0
eq
load 11
push 0
index
sub
load 10
mul
add
push -4
push 4
clamp
print
load 2
push 0.97
mul
load 5
push 1
eq
load 11
push 1
index
sub
load 10
mul
add
push -4
push 4
clamp
print
load 3
push 0.97
mul
load 5
push 2
eq
load 11
push 2
index
sub
load 10
mul
add
push -4
push 4
clamp
print
load 4
push 0.97
mul
load 5
push 3
eq
load 11
push 3
index
sub
load 10
mul
add
push -4
push 4
clamp
print
halt
predict:
push 0
store 12
load 11
push 1
index
load 11
load 12
index
gt
jz next1
push 1
store 12
next1:
load 11
push 2
index
load 11
load 12
index
gt
jz next2
push 2
store 12
next2:
load 11
push 3
index
load 11
load 12
index
gt
jz next3
push 3
store 12
next3:
output:
load 12
print
load 11
push 0
index
print
load 11
push 1
index
print
load 11
push 2
index
print
load 11
push 3
index
print
halt
