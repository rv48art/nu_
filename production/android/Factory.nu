# A private emulator may retain owner-supplied test packages.
# A handset candidate fails closed on any unverified file in a split set.
# @input verified
push 0
jz deny
# @input identity
push 0
jz deny
# @input development
push 1
jz appcheck
# @input private
push 0
jz replace
push "test-only"
print
halt
appcheck:
# @input compatible
push 0
jz deny
push "include"
print
halt
replace:
push "replace"
print
halt
deny:
push "reject"
print
halt
