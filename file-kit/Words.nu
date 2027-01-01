# SPDX-License-Identifier: GPL-3.0-or-later
# Read UTF-8 text in Text lines mode. No text is printed.
# A word is a run between spaces, tabs or the separators below.
# A paragraph is a run of non-blank lines.
# Characters count Unicode code points, excluding line breaks and initial BOM.
# @slot event 0
# @slot number 1
# @slot bytes 4
# @slot line 8
# @slot width 30
# @slot pos 31
# @slot char 32
# @slot inword 33
# @slot content 34
# @slot words 512
# @slot paragraphs 513
# @slot characters 514
# @slot previous 515
# @slot wide 516
load @event
jz start
load @event
push 2
eq
jz record
load @wide
jz report
push "Over 1024 characters on line"
print
load @wide
print
halt

start:
push 0
store @words
push 0
store @paragraphs
push 0
store @characters
push 0
store @previous
push 0
store @wide
halt

record:
load @wide
jz check
halt
check:
load @line
len
store @width
load @width
push 1024
le
jz too_wide
load @characters
load @width
add
store @characters
push 0
store @pos
push 0
store @inword
push 0
store @content

next:
load @pos
load @width
lt
jz finish
load @line
load @pos
index
store @char
load @pos
push 1
add
store @pos
load @char
push " "
text_equal
load @char
push "\t"
text_equal
add
load @char
push "\u00a0"
text_equal
add
load @char
push "\u202f"
text_equal
add
load @char
push "\u3000"
text_equal
add
jz letter
push 0
store @inword
jump next

letter:
load @inword
jz newword
jump next
newword:
load @words
push 1
add
store @words
push 1
store @inword
push 1
store @content
jump next

finish:
load @previous
jz boundary
jump remember
boundary:
load @paragraphs
load @content
add
store @paragraphs
remember:
load @content
store @previous
halt

too_wide:
load @number
store @wide
halt

report:
push "Words"
print
load @words
print
push "Paragraphs"
print
load @paragraphs
print
push "Lines"
print
load @number
print
push "Characters"
print
load @characters
print
push "File bytes"
print
load @bytes
print
halt
