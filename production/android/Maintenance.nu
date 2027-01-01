# Only signed, matching updates on the selected Android emulator are eligible.
# @input virtual
push 0
jz refuse
# @input approved
push 0
jz refuse
# @input verified
push 0
jz refuse
# @input patched
push 0
jz update
push "current"
print
halt
update:
# @input original
push 0
jz refuse
# @input apply
push 0
jz ready
push "update"
print
halt
ready:
push "available"
print
halt
refuse:
push "stop"
print
halt
