# SPDX-License-Identifier: GPL-3.0-or-later
# auku_. Each question starts private. Never route a book or chat history here.
# Slot 0 is 0 for other text, 1 for a factual question, 2 for a direct search.
# Slot 1 is 1 if WebScope accepted this query. Slot 2 marks a personal question.
# Slot 3 is the user's quick answer preference. Slot 4 is question length.
# Return 0 for chat, 1 for review, 2 for live search, 3 to offer a choice.
load 0
push 2
eq
jz basic
load 1
jz review
load 3
jz review
jump ask

basic:
load 0
push 1
eq
jz chat
load 1
jz chat
load 2
jz length
jump chat
length:
load 4
push 3
ge
jz chat
load 4
push 164
le
jz chat
load 3
jz offer

ask:
push 2
print
halt
offer:
push 3
print
halt
review:
push 1
print
halt
chat:
push 0
print
halt
