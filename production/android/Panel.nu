# Entry points for the Windows maintenance window.
# An installation requires a fresh check and a separate, explicit action.
# @input busy
push 0
jz idle
push "wait"
print
halt
idle:
# @input checked
push 0
jz inspect
# @input available
push 0
jz current
# @input consent
push 0
jz offer
push "apply"
print
halt
offer:
push "offer"
print
halt
current:
push "current"
print
halt
inspect:
push "inspect"
print
halt
