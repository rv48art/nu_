# nu_ OS / explicit web search consent
# Local questions stay local. The caller must pass a typed search request.
# Output 0 stays offline, 1 permits public search, 2 asks for shorter or safer text.
# @input requested
push 0
jz local
# @input enabled
push 0
jz local
# @input private
push 0
jz size
push 2
print
halt

size:
# @input length
push 0
store 0
load 0
push 1
ge
jz edit
load 0
push 300
le
jz edit
push 1
print
halt

edit:
push 2
print
halt

local:
push 0
print
halt
