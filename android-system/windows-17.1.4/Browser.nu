# On a fresh virtual phone, ask before letting the built-in browser use location.
# Leave later choices, updates and managed permissions with Android.
# @input new_profile
push 0
jz leave
# @input original
push 0
jz leave
# @input eligible
push 0
jz leave
# @input granted
push 0
jz off
# @input by_default
push 0
jz leave
push "ask"
print
halt
off:
push "off"
print
halt
leave:
push "leave"
print
halt
