# Read comma-separated text in Text lines mode. Count logical records.
# First row sets the expected column count. A blank row has one empty field.
# Accept quoted commas, doubled double quotes and quoted line breaks.
# A physical line can have up to 1024 characters.
# @slot event 0
# @slot line_number 1
# @slot line 8
# @slot pos 100
# @slot char 101
# @slot length 102
# @slot fields 512
# @slot first 513
# @slot rows 514
# @slot ragged 515
# @slot state 516
# @slot problem 517
# @slot reason 518
load @event
jz start
load @event
push 2
eq
jz line
load @problem
jz finish
load @reason
print
load @problem
print
halt

start:
push 1
store @fields
push 0
store @first
push 0
store @rows
push 0
store @ragged
push 0
store @state
push 0
store @problem
halt

line:
load @problem
jz check_length
halt
check_length:
load @line
len
store @length
load @length
push 1024
le
jz too_wide
push 0
store @pos

next:
load @pos
load @length
lt
jz end_line
load @line
load @pos
index
store @char
load @pos
push 1
add
store @pos
load @char
push "\""
text_equal
jz not_quote
# 0 new field, 1 unquoted, 2 quoted, 3 after a closing quote.
load @state
push 1
ne
jz bad_quote
load @state
push 2
eq
jz open_quote
push 3
store @state
jump next
open_quote:
push 2
store @state
jump next
not_quote:
load @state
push 2
ne
jz next
load @char
push ","
text_equal
jz content
load @fields
push 1
add
store @fields
push 0
store @state
jump next
content:
load @state
push 3
ne
jz bad_quote
push 1
store @state
jump next
end_line:
load @state
push 2
ne
jz done
load @rows
jz first_row
load @ragged
load @fields
load @first
ne
add
store @ragged
jump row
first_row:
load @fields
store @first
row:
load @rows
push 1
add
store @rows
push 0
store @state
push 1
store @fields
done:
halt

bad_quote:
push "Check quotes on line"
jump remember
too_wide:
push "Over 1024 characters on line"
remember:
store @reason
load @line_number
store @problem
halt
finish:
load @state
push 2
ne
jz incomplete
push "Rows including first"
print
load @rows
print
push "Columns in first row"
print
load @first
print
push "Rows with another width"
print
load @ragged
print
push "Text lines"
print
load @line_number
print
halt
incomplete:
push "Unclosed quote at end of file"
print
halt
