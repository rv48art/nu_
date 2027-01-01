# SPDX-License-Identifier: GPL-3.0-or-later
# nu_ Files, share the export decision across desktop and phone
# kind 1 picture 2 audio 3 video 4 program 5 document
# target 0 original 1 picture 2 WAV 3 movie 4 program source 5 program build
# result 0 decline 1 restore 2 convert 3 confirm program export
# @input verified
push 0
jz deny
# @input kind
push 0
store 0
# @input target
push 0
store 1
# @input supported
push 0
jz deny
load 0
push 1
ge
jz deny
load 0
push 5
le
jz deny
load 1
jz original
load 1
push 1
eq
jz sound
load 0
push 1
eq
jz deny
jump convert
sound:
load 1
push 2
eq
jz movie
load 0
push 2
eq
jz also_movie
jump convert
also_movie:
load 0
push 3
eq
jz deny
jump convert
movie:
load 1
push 3
eq
jz program
load 0
push 3
eq
jz deny
jump convert
program:
load 0
push 4
eq
jz deny
load 1
push 4
eq
jz build
jump confirm
build:
load 1
push 5
eq
jz deny
jump confirm
original:
load 0
push 4
eq
jz restore
confirm:
push 3
print
halt
restore:
push 1
print
halt
convert:
push 2
print
halt
deny:
push 0
print
halt
