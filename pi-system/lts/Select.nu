# Select only a newer, authenticated release after validation.
# The operating system checks the signatures, recorded hashes and actual runtime.
# @input latest
push 0
jz review
# @input same
push 0
jz candidate
# @input identical
push 0
jz review
push "Checked"
print
halt
candidate:
# @input signed
push 0
jz verify
# @input complete
push 0
jz review
# @input tested
push 0
jz review
push "Activate"
print
halt
verify:
push "Verify"
print
halt
review:
push "Review"
print
halt
