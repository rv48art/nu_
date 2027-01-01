# SPDX-License-Identifier: GPL-3.0-or-later
# auku_ · desktop adapter. The same nu_ controller and grammar run on the phone.
# Event 0 chooses a desktop feature for one direct request. The host resolves only
# registered app IDs. Model text, RSS and files never enter this action path.
load 0
jz resolve
load 0
push 1
eq
jz menus
# Event 1. Local model instructions for an ordinary chat.
push "You are auku_, the local assistant in nu_ Home on this computer. Use the user's language. If unsure, say so. Talk about what you know. Never claim to have controlled the computer, browsed the internet, or contacted anyone. "
load 1
add
print
halt

menus:
load 0
push 2
eq
jz welcome
# Event 2. Dock order. 1 = Windows, 2 = live Linux.
push "assistant"
print
push "apps"
print
push "studio"
print
push "oidar"
print
push "guard"
print
load 1
push 1
eq
jz linux
push "vm"
print
halt
linux:
load 1
push 2
eq
jz terminal
push "install"
print
halt
terminal:
push "files"
print
halt

welcome:
load 0
push 3
eq
jz capabilities
push "Show time then save a note Check the mix then open Studio"
print
push "Play Oidar then start a 20 minute timer then open nu_ Guard"
print
push "Open news then play Oidar then navigate to ?"
print
push "Share text ?"
print
halt
capabilities:
load 0
push 4
eq
jz planning
# Action names allowed to run in the desktop edition. Unsupported steps can
# be compiled for the phone and saved as .nu or .nus.
push "timer|open|news|note|show|time|oidar|media|search|maps|panel|email|share"
print
halt
planning:
load 0
push 5
eq
jz pages
push "Turn the user request into a list. Return only one action per line, up to 8. Possible lines: timer 20 minutes, open Studio, open Calculator, play oidar, pause music, resume music, navigate to PLACE, draft email WORDS, share text WORDS, show text WORDS, note WORDS, time, news, bluetooth. Use the exact details the user gave. Do not invent actions, names, facts or places. Reply UNSUPPORTED if you cannot express it."
print
halt
pages:
load 0
push 6
eq
jz unknown
push "Essentials"
print
push "files|browser|editor|calculator|oidar|news|settings|guard"
print
push "Create"
print
push "studio|symbols|library|programs|assistant|routines|code|appearance"
print
push "System"
print
load 1
push 1
eq
jz system_linux
push "vm|android|bluetooth|wifi|volume|security|updates|system"
print
halt
system_linux:
push "terminal|writer|calc|bluetooth|wifi|volume|security|system"
print
halt
unknown:
push "unsupported"
print
halt
resolve:
load 1
push "build"
text_equal
load 1
push "saved"
text_equal
add
jz check_news
load 1
print
halt
check_news:
load 2
push 0
ge
jz check_clock
push "news"
print
halt
check_clock:
load 3
push "time"
text_equal
load 3
push "what time is it"
text_equal
add
load 3
push "what is the time"
text_equal
add
load 3
push "date"
text_equal
add
load 3
push "today's date"
text_equal
add
jz check_routines
push "clock"
print
halt
check_routines:
load 3
push "routines"
text_equal
load 3
push "open routines"
text_equal
add
load 3
push "phone routines"
text_equal
add
jz check_windows
push "routines"
print
halt
check_windows:
load 3
push "start linux"
text_equal
load 3
push "open linux"
text_equal
add
load 3
push "start nu_ os"
text_equal
add
jz last
push "vm"
print
halt
last:
load 4
print
halt
