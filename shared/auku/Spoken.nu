# SPDX-License-Identifier: GPL-3.0-or-later
# auku_ · spoken app names · input slot 0 is the complete normalised utterance.
# A name is never matched inside a book, query or sentence. Output 1 means
# a direct nickname. Output 2 requires a second, explicit choice. Output 0
# returns the original transcript to Route.nu without changing it.
# open Yolk Volt
load 0
push "open volt"
text_equal
load 0
push "open the eel game"
text_equal
add
load 0
push "open yolk volt"
text_equal
add
load 0
push "open yolk"
text_equal
add
load 0
push "open the eel"
text_equal
add
load 0
push "play the eel game"
text_equal
add
jz another_0
push 1
print
push "open Yolk Volt"
print
halt
another_0:
# open Yolk Volt
load 0
push "open your vault"
text_equal
load 0
push "open yolk vault"
text_equal
add
load 0
push "open york vault"
text_equal
add
load 0
push "open york volt"
text_equal
add
load 0
push "open your volt"
text_equal
add
load 0
push "open yoke volt"
text_equal
add
jz another_1
push 2
print
push "open Yolk Volt"
print
halt
another_1:
# open Shamwui
load 0
push "open sham we"
text_equal
load 0
push "open sham wee"
text_equal
add
load 0
push "open sham we we"
text_equal
add
load 0
push "open sham wee wee"
text_equal
add
load 0
push "open the synth"
text_equal
add
load 0
push "open the synthesizer"
text_equal
add
load 0
push "open the synthesiser"
text_equal
add
load 0
push "open synth"
text_equal
add
load 0
push "open music studio"
text_equal
add
jz another_2
push 1
print
push "open Shamwui"
print
halt
another_2:
# open Shamwui
load 0
push "open sham louis"
text_equal
load 0
push "open sham will"
text_equal
add
load 0
push "open shamu"
text_equal
add
load 0
push "open sham woo"
text_equal
add
load 0
push "open sham oui"
text_equal
add
jz another_3
push 2
print
push "open Shamwui"
print
halt
another_3:
# open Mono Messenger
load 0
push "open mono messenger"
text_equal
load 0
push "open mono message"
text_equal
add
jz another_4
push 1
print
push "open Mono Messenger"
print
halt
another_4:
# open Mono Messenger
load 0
push "open mano messenger"
text_equal
load 0
push "open mona messenger"
text_equal
add
load 0
push "open mono messanger"
text_equal
add
jz another_5
push 2
print
push "open Mono Messenger"
print
halt
another_5:
# open nu_ apps
load 0
push "open new apps"
text_equal
load 0
push "show new apps"
text_equal
add
load 0
push "open nu apps"
text_equal
add
load 0
push "show nu apps"
text_equal
add
jz another_6
push 1
print
push "open nu_ apps"
print
halt
another_6:
# open Paradise Globe
load 0
push "open globe"
text_equal
load 0
push "open the globe game"
text_equal
add
load 0
push "play the globe game"
text_equal
add
jz another_7
push 1
print
push "open Paradise Globe"
print
halt
another_7:
# open auku_
load 0
push "open argue"
text_equal
load 0
push "open ah koo"
text_equal
add
load 0
push "open ah ku"
text_equal
add
jz another_8
push 2
print
push "open auku_"
print
halt
another_8:
# pause music
load 0
push "cause music"
text_equal
load 0
push "pause the musical"
text_equal
add
jz another_9
push 2
print
push "pause music"
print
halt
another_9:
# A prefixed request still needs a clear intent.
load 0
push "hey octo open studio"
text_equal
load 0
push "hey aku open studio"
text_equal
add
jz ordinary
push 2
print
push "open studio"
print
halt
ordinary:
push 0
print
push ""
print
halt
