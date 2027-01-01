# nu_ OS / release decision
# Hosts authenticate the signed metadata and verify the exact package hash.
# 0 keeps the active build. 1 stages a compatible build for self-tests.
# 2 stops the update. A signed rollback never activates.
# @input authentic
push 1
jz reject
# @input compatible
push 1
jz reject
# @input active
push 500001
store 0
# @input offered
push 500001
store 1
load 0
push 0
ge
jz reject
load 1
load 0
ge
jz reject
load 1
load 0
eq
jz stage
# @input bootstrap
push 0
jz current

stage:
push 1
print
halt

reject:
push 2
print
halt

current:
push 0
print
halt
