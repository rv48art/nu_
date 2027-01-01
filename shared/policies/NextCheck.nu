# nu_ OS / determine due checks. Ages and intervals are seconds.
# -1 means no confirmation yet or an implausible clock.
# 0 waits. 1 checks definitions. 2 checks the engine. 3 checks both.
push 0
store 0
# @input feed_enabled
push 1
jz engine
# @input feed_age
push -1
store 1
load 1
push 0
ge
jz feed_due
load 1
# @input feed_interval
push 21600
ge
jz engine
feed_due:
push 1
store 0

engine:
# @input engine_enabled
push 1
jz show
# @input engine_age
push -1
store 2
load 2
push 0
ge
jz engine_due
load 2
# @input engine_interval
push 86400
ge
jz show
engine_due:
load 0
push 2
add
store 0
show:
load 0
print
halt
