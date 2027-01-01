# SPDX-License-Identifier: GPL-3.0-or-later
# auku_. Rank one original sentence for a passage-based summary.
# 0 length, 1 common terms (0..100), 2 leading sentence, 3 punctuation,
# 4 closeness to requested position (0..100), 5 table/noise flag,
# 6 mostly CJK, 7 explicitly requested focus terms (percentage or -1).
# Return 0 for unusable material. No characters from the book are executable.
load 5
jz allowed
jump skip
allowed:
load 0
push 460
le
jz skip
load 0
push 17
ge
load 6
load 0
push 7
ge
mul
add
jz skip

# Reward coverage and meaningful repeated terms.
load 1
push 40
mul
push 100
div
load 4
push 4
div
add
push 1
add
store 8
load 7
push 0
ge
jz sentence
load 7
jz skip
load 7
push 2
mul
load 8
add
store 8
sentence:
load 0
push 44
ge
load 6
add
jz style
load 0
push 220
le
jz style
load 8
push 17
add
store 8
style:
load 8
load 2
push 9
mul
add
load 3
push 11
mul
add
print
halt
skip:
push 0
print
halt
