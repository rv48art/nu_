# SPDX-License-Identifier: GPL-3.0-or-later
# Compare two short text files supplied with --read left=... --read right=...
# The browser also uses this rule on the verified SHA-256 values.
# In that case it passes a separate byte-for-byte result in "exact".
# Running without files compares these two demonstration strings.
# @input left
push "Blue"
# @input right
push "Gold"
text_equal
jz changed
# @input exact
push 1
jz changed
push "Same contents"
print
halt
changed:
push "Different contents"
print
halt
