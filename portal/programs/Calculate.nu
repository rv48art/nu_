# SPDX-License-Identifier: GPL-3.0-or-later
# Slots 0 and 1 are operands. Slot 2 selects the operation.
op0:
load 2
push 0
eq
jz op1
load 0
load 1
add
print
halt
op1:
load 2
push 1
eq
jz op2
load 0
load 1
sub
print
halt
op2:
load 2
push 2
eq
jz op3
load 0
load 1
mul
print
halt
op3:
load 2
push 3
eq
jz op4
load 0
load 1
true_div
print
halt
op4:
halt
