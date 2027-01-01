# nu_ Guard · PC and Raspberry Pi
# @input engine
push 0
jz engine_missing
# @input definitions
push 0
jz db_missing
# @input recent
push 0
jz stale
# @input refresh
push 0
jz signatures
# @input updater
push 0
jz scheduled
# @input verified
push 0
jz check_now
# @input updates
push 0
jz system
push "On-demand scans ready"
print
halt
engine_missing:
push "Check the signed Guard engine"
print
halt
db_missing:
push "Download the virus definitions"
print
halt
stale:
push "Refresh the virus definitions"
print
halt
signatures:
push "Check automatic signature updates"
print
halt
scheduled:
push "Check the Guard engine timer"
print
halt
check_now:
push "Check for a newer Guard engine"
print
halt
system:
push "Review Debian security updates"
print
halt
