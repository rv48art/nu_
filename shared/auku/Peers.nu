# SPDX-License-Identifier: GPL-3.0-or-later
# External assistants. Never merge with local history, actions or automatic web answers.
# Input 0 is mode (0 share sheet, 1 HTTPS chat, 2 reply). 1 is prompt length,
# 2 is a validated endpoint flag, 3 is model length, 4 is confirmed or trusted response.
# Host rechecks all constraints before dispatch. No token passes through this VM.
load 0
push 2
eq
jz request
load 1
push 1
ge
load 1
push 12000
le
mul
load 4
mul
jz block
push "read-only"
print
halt
request:
load 1
push 1
ge
load 1
push 4000
le
mul
jz empty
load 0
push 0
eq
jz remote
load 4
jz review
push "chooser"
print
halt
remote:
load 0
push 1
eq
load 2
mul
jz endpoint
load 3
push 1
ge
load 3
push 128
le
mul
jz model
load 4
jz review
push "chat"
print
halt
review:
push "review"
print
halt
endpoint:
push "endpoint"
print
halt
model:
push "model"
print
halt
empty:
push "empty"
print
halt
block:
push "block"
print
halt
