# nu_ OS / Auku search summary selection
# Prefer relevant full sentences. A local model may vote for a result number.
# Each vote is a single bit. No generated text is displayed as source material.
# An unverified or empty source always gets 0.
# @input eligible
push 0
jz ignore
push 1
# @input overlap
push 0
push 0
gt
add
# @input sentence
push 0
push 0
gt
add
# @input chosen
push 0
push 0
gt
add
print
halt

ignore:
push 0
print
halt
