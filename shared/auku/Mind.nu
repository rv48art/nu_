# SPDX-License-Identifier: GPL-3.0-or-later
# auku_ · Conversation plan. Typed actions stay under auku_.nu.
# Event 0 chooses a local topic. Flags represent vocabulary from this file.
# Event 1 chooses the instruction for the learned style.
# Event 2 builds the local model guidance with the personal instruction.
# @topic 1 how make setup install steps fix repair help guide start learn create use build
# @topic 2 explain why does about tell meaning means is are what who define
# @topic 3 poem story book music draw design image write sing lyrics creative art compose
# @topic 4 python javascript program code function compiler nu_ app variable coding debug
load 0
push 0
eq
jz style
load 4
jz creative
push "Code"
print
halt
creative:
load 3
jz task
push "Creative"
print
halt
task:
load 1
jz topic
push "How-to"
print
halt
topic:
load 2
jz general
push "Knowledge"
print
halt
general:
push "General"
print
halt
style:
load 0
push 1
eq
jz assemble
load 1
push 0
eq
jz short
push "Give a clear answer and include helpful context."
print
halt
short:
load 1
push 1
eq
jz sequence
push "Keep the answer concise. Use one or two short sentences."
print
halt
sequence:
load 1
push 2
eq
jz examples
push "Use a short numbered list of steps with one action per step."
print
halt
examples:
push "Start with a concrete example and explain it briefly."
print
halt
assemble:
push "You are auku_, the offline assistant built into nu_ Home on Android. Reply in the user's language. If unsure, say so. You cannot browse or perform actions in a conversation. Do not claim to send messages. "
load 1
add
print
halt
