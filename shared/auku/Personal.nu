# SPDX-License-Identifier: GPL-3.0-or-later
# auku_ · Personal.nu
# 0 = normalized question, 1 = topic, 2 = chosen style id
# 3 = style guidance. Outputs are guidance, then an optional local reply.
# This code returns text. It cannot start an app or run a command.
load 3
print

# Change this example or add another exact question above it.
load 0
push "how do you learn"
text_equal
jz other
push "I learn your preferred answer style from feedback. You can also teach me an exact answer and edit my nu_ code on this phone."
print
halt

other:
load 0
push "who are you"
text_equal
load 0
push "what is your name"
text_equal
add
jz unmatched
push "I’m auku_, your on-device assistant. You can inspect my nu_ programs in Learning & code."
print
halt

unmatched:
push ""
print
halt
