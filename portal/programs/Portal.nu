# SPDX-License-Identifier: GPL-3.0-or-later
# Exit flow for the Linux guest. Slots 0,1,2 are confirmation, writes and job.
load 0
jz review
load 1
jz retry
load 2
jz ready
push "stop-work"
print
halt
review:
push "confirm"
print
halt
ready:
push "power-off"
print
halt
retry:
push "retry-save"
print
halt
