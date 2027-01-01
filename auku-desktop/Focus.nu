# SPDX-License-Identifier: GPL-3.0-or-later
# auku_ 7B • focus for one conversation
# Input 0 is the user's selection. Input 1 is the inferred topic.
# Return the title, learning topic, guidance and composer hint.
load 0
push 1
eq
jz write
push "Explain"
print
push "Knowledge"
print
push "Start with an intuitive explanation in plain language. Use one concrete example. Define any necessary specialist terms and distinguish assumptions from facts."
print
push "What would you like to understand?"
print
halt
write:
load 0
push 2
eq
jz code
push "Write"
print
push "Creative"
print
push "Draft the actual text for the intended reader. Preserve names, facts and voice. Use a short placeholder for any essential fact you do not know. Return the draft first."
print
push "What should we write, and for whom?"
print
halt
code:
load 0
push 3
eq
jz plan
push "Code"
print
push "Code"
print
push "Address the programming task directly. Use the user's language or framework. Include a small verification case and its expected result. Distinguish tested facts from predictions."
print
push "Describe a feature or paste a bug…"
print
halt
plan:
load 0
push 4
eq
jz auto
push "Plan"
print
push "How-to"
print
push "Identify the desired result and work backwards to a short ordered plan. Surface the main dependency, give one concrete first action, and include a way to check completion."
print
push "What do you want to get done?"
print
halt
auto:
push "Auto"
print
load 1
print
push ""
print
push "Message auku_"
print
halt
