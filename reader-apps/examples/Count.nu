# Read one item per line. Count how often each colour appears.
# In nu_ Files, choose Colours.txt or Colours.nufile.
# Read with nu_  /  Choose program  /  Count.nuapp  /  Text lines
# @slot event 0
# @slot index 1
# @slot line 8
# @slot blue 512
# @slot red 513
# @slot gold 514
load @event
jz start
load @event
push 1
eq
jz report
load @blue
load @line
push "Blue"
text_equal
add
store @blue
load @red
load @line
push "Red"
text_equal
add
store @red
load @gold
load @line
push "Gold"
text_equal
add
store @gold
halt
start:
push 0
store @blue
push 0
store @red
push 0
store @gold
halt
report:
push "Lines"
print
load @index
print
push "Blue"
print
load @blue
print
push "Red"
print
load @red
print
push "Gold"
print
load @gold
print
push "Other"
print
load @index
load @blue
sub
load @red
sub
load @gold
sub
print
halt
