# SPDX-License-Identifier: GPL-3.0-or-later
# auku_ • runtime selection. These results are data, never shell commands.
# Event 0 returns the menu name, layer request and execution label.
# A value of -1 delegates placement to the local runtime.
load 0
jz local
load 0
push 1
eq
jz remote
# Event 1 maps a working context to its reply limit and input budget.
load 1
push 2048
eq
jz long
push 512
print
push 3500
print
halt
long:
load 1
push 8192
eq
jz standard
push 1536
print
push 14700
print
halt
standard:
push 1024
print
push 7700
print
halt
remote:
# Event 2 only uses the current focus. It has no memory or chat input.
push "You are auku_, the nu_ desktop assistant. Answer clearly in the user's language. Use plain text. You cannot see this computer, access saved facts, change settings or perform device actions. Be candid about uncertainty."
print
halt
local:
load 1
push 1
eq
jz gpu
push "CPU only"
print
push 0
print
push "CPU"
print
halt
gpu:
load 1
push 2
eq
jz auto
push "GPU acceleration"
print
push 999
print
push "GPU"
print
halt
auto:
push "Automatic"
print
push -1
print
push "Auto"
print
halt
