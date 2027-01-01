# SPDX-License-Identifier: GPL-3.0-or-later
# auku_. The entry point of the assistant for nu_ Home.
# Only this installed program and its companion grammars produce action IDs.
# Neither a language model answer nor a web result is an action.
# 0 — Direct request. Choose from the exact command and the Route.nu fallback.
load 0
push 0
eq
jz aliases
load 1
push "open oidar"
text_equal
load 1
push "oidar"
text_equal
add
load 1
push "open radio"
text_equal
add
load 1
push "play radio"
text_equal
add
load 1
push "open the radio"
text_equal
add
load 1
push "open video player"
text_equal
add
load 1
push "open podcasts"
text_equal
add
load 1
push "open tv"
text_equal
add
load 1
push "open media player"
text_equal
add
load 1
push "open oy dar"
text_equal
add
load 1
push "open oh dar"
text_equal
add
load 1
push "open oi dar"
text_equal
add
load 1
push "open oi darr"
text_equal
add
load 1
push "open oid ar"
text_equal
add
load 1
push "open oyder"
text_equal
add
jz more_services
push "oidar"
print
halt
more_services:
load 1
push "connect to another ai"
text_equal
load 1
push "connect ai"
text_equal
add
load 1
push "other ai"
text_equal
add
load 1
push "connect to other ais"
text_equal
add
load 1
push "ask another ai"
text_equal
add
load 1
push "ai connections"
text_equal
add
load 1
push "external ai"
text_equal
add
load 1
push "other assistants"
text_equal
add
load 1
push "other ais"
text_equal
add
load 1
push "open other ai"
text_equal
add
load 1
push "connect to ai"
text_equal
add
load 1
push "other models"
text_equal
add
jz more_headlines
push "peers"
print
halt
more_headlines:
load 1
push "news"
text_equal
load 1
push "open news"
text_equal
add
load 1
push "headlines"
text_equal
add
load 1
push "today's headlines"
text_equal
add
load 1
push "today's news"
text_equal
add
load 1
push "news today"
text_equal
add
load 1
push "the news"
text_equal
add
load 1
push "tell me the news"
text_equal
add
load 1
push "what's in the news"
text_equal
add
load 1
push "what's in the news today"
text_equal
add
load 1
push "what is in the news today"
text_equal
add
load 1
push "read me the news"
text_equal
add
load 1
push "what's happening today"
text_equal
add
load 1
push "news briefing"
text_equal
add
load 1
push "current events"
text_equal
add
load 1
push "breaking news"
text_equal
add
jz local_settings
push "news"
print
halt
local_settings:
# Learning tools
load 1
push "auku settings"
text_equal
load 1
push "my auku"
text_equal
add
load 1
push "learning"
text_equal
add
load 1
push "edit auku"
text_equal
add
load 1
push "auku learning"
text_equal
add
jz not_profile
push "profile"
print
halt
not_profile:
load 1
push "how did you do that"
text_equal
load 1
push "show process"
text_equal
add
load 1
push "show your process"
text_equal
add
jz not_trace
push "trace"
print
halt
not_trace:
# mono
load 1
push "open mono"
text_equal
load 1
push "mono"
text_equal
add
load 1
push "open mono messenger"
text_equal
add
load 1
push "mono messenger"
text_equal
add
load 1
push "messages"
text_equal
add
load 1
push "open messages"
text_equal
add
jz main0
push "mono"
print
halt
main0:
# shamwui
load 1
push "open shamwui"
text_equal
load 1
push "shamwui"
text_equal
add
load 1
push "nu_ shamwui"
text_equal
add
jz main1
push "shamwui"
print
halt
main1:
# volt
load 1
push "yolk volt"
text_equal
load 1
push "play yolk volt"
text_equal
add
load 1
push "play nu_ yolk volt"
text_equal
add
jz main2
push "volt"
print
halt
main2:
# globe
load 1
push "paradise globe"
text_equal
load 1
push "play paradise globe"
text_equal
add
load 1
push "play nu_ paradise globe"
text_equal
add
jz main3
push "globe"
print
halt
main3:
# editions
load 1
push "nu apps"
text_equal
load 1
push "nu_ apps"
text_equal
add
jz main4
push "editions"
print
halt
main4:
# preferences
load 1
push "speak"
text_equal
load 1
push "voice"
text_equal
add
load 1
push "voice settings"
text_equal
add
jz main5
push "preferences"
print
halt
main5:
# volume
load 1
push "volume"
text_equal
jz main6
push "volume"
print
halt
main6:
# books
load 1
push "summaries"
text_equal
load 1
push "books"
text_equal
add
load 1
push "summarize a book"
text_equal
add
load 1
push "read a book"
text_equal
add
jz main7
push "books"
print
halt
main7:
# player
load 1
push "play a song"
text_equal
load 1
push "music player"
text_equal
add
jz main8
push "player"
print
halt
main8:
# bluetooth
load 1
push "connect to my car"
text_equal
load 1
push "car bluetooth"
text_equal
add
jz main9
push "bluetooth"
print
halt
main9:
# browser
load 1
push "search the web"
text_equal
load 1
push "web search"
text_equal
add
load 1
push "web"
text_equal
add
jz main10
push "browser"
print
halt
main10:
# guard
load 1
push "open guard"
text_equal
load 1
push "open antivirus"
text_equal
add
load 1
push "open nu_ guard"
text_equal
add
load 1
push "nu_ guard"
text_equal
add
load 1
push "guard"
text_equal
add
load 1
push "antivirus"
text_equal
add
load 1
push "virus scan"
text_equal
add
load 1
push "scan my phone"
text_equal
add
jz main11
push "guard"
print
halt
main11:
# games
load 1
push "open games"
text_equal
load 1
push "games"
text_equal
add
load 1
push "show my games"
text_equal
add
load 1
push "my games"
text_equal
add
jz main12
push "games"
print
halt
main12:
# apps
load 1
push "apps"
text_equal
load 1
push "all apps"
text_equal
add
load 1
push "open apps"
text_equal
add
jz main13
push "apps"
print
halt
main13:
# pages
load 1
push "app pages"
text_equal
load 1
push "show app pages"
text_equal
add
load 1
push "open pages"
text_equal
add
load 1
push "show pages"
text_equal
add
load 1
push "manage app pages"
text_equal
add
load 1
push "organize apps"
text_equal
add
load 1
push "organise apps"
text_equal
add
jz main14
push "pages"
print
halt
main14:
# studio
load 1
push "studio"
text_equal
load 1
push "open studio"
text_equal
add
load 1
push "nu_ studio"
text_equal
add
jz main15
push "studio"
print
halt
main15:
# symbols
load 1
push "symbols"
text_equal
load 1
push "open symbols"
text_equal
add
load 1
push "nu_ symbols"
text_equal
add
jz main16
push "symbols"
print
halt
main16:
# train
load 1
push "train a classifier"
text_equal
load 1
push "classifier"
text_equal
add
load 1
push "train"
text_equal
add
jz main17
push "train"
print
halt
main17:
# appearance
load 1
push "appearance"
text_equal
load 1
push "colours"
text_equal
add
load 1
push "colors"
text_equal
add
jz main18
push "appearance"
print
halt
main18:
# switcher
load 1
push "switch"
text_equal
load 1
push "switch home"
text_equal
add
jz main19
push "switcher"
print
halt
main19:
# home
load 1
push "home"
text_equal
jz main20
push "home"
print
halt
main20:
# settings
load 1
push "settings"
text_equal
load 1
push "home settings"
text_equal
add
jz main21
push "settings"
print
halt
main21:
# health
load 1
push "run checks"
text_equal
jz main22
push "health"
print
halt
main22:
# clock
load 1
push "time"
text_equal
load 1
push "what time"
text_equal
add
load 1
push "tell me the time"
text_equal
add
load 1
push "what time is it"
text_equal
add
load 1
push "what's the time"
text_equal
add
load 1
push "what is the time"
text_equal
add
load 1
push "date"
text_equal
add
load 1
push "today"
text_equal
add
load 1
push "what is the date"
text_equal
add
load 1
push "what's today's date"
text_equal
add
load 1
push "what day is it"
text_equal
add
load 1
push "what time is it now"
text_equal
add
jz main23
push "clock"
print
halt
main23:
# help
load 1
push "help"
text_equal
load 1
push "what can you do"
text_equal
add
jz main24
push "help"
print
halt
main24:
# code
load 1
push "code"
text_equal
load 1
push "open code"
text_equal
add
load 1
push "open code studio"
text_equal
add
load 1
push "code studio"
text_equal
add
load 1
push "write code"
text_equal
add
load 1
push "help me write code"
text_equal
add
load 1
push "help me code"
text_equal
add
load 1
push "help with code"
text_equal
add
load 1
push "let's code"
text_equal
add
load 1
push "coding"
text_equal
add
load 1
push "nu_ code"
text_equal
add
load 1
push "code help"
text_equal
add
load 1
push "code assistant"
text_equal
add
load 1
push "open code assistant"
text_equal
add
load 1
push "coding help"
text_equal
add
load 1
push "write some code"
text_equal
add
jz main25
push "code"
print
halt
main25:
# convert-code
load 1
push "translate code"
text_equal
load 1
push "code translator"
text_equal
add
load 1
push "translate code to nu_"
text_equal
add
load 1
push "convert code"
text_equal
add
load 1
push "translate code from nu_"
text_equal
add
load 1
push "translate code to new"
text_equal
add
load 1
push "translate code from new"
text_equal
add
jz main26
push "convert-code"
print
halt
main26:
load 2
print
halt

# 1 — Alias of a requested Android shortcut. Default is exact launcher lookup.
aliases:
load 0
push 1
eq
jz choices
# auku
load 1
push "auku"
text_equal
load 1
push "nuhome"
text_equal
add
jz alias0
push "auku"
print
halt
alias0:
# guard
load 1
push "guard"
text_equal
load 1
push "nuguard"
text_equal
add
load 1
push "antivirus"
text_equal
add
jz alias1
push "guard"
print
halt
alias1:
# shamwui
load 1
push "shamwui"
text_equal
load 1
push "nushamwui"
text_equal
add
jz alias2
push "shamwui"
print
halt
alias2:
# original
load 1
push "originalshamwui"
text_equal
jz alias3
push "original"
print
halt
alias3:
# volt
load 1
push "yolkvolt"
text_equal
load 1
push "nuyolkvolt"
text_equal
add
load 1
push "yorkvolt"
text_equal
add
jz alias4
push "volt"
print
halt
alias4:
# globe
load 1
push "paradiseglobe"
text_equal
load 1
push "nuparadiseglobe"
text_equal
add
jz alias5
push "globe"
print
halt
alias5:
# mono
load 1
push "mono"
text_equal
load 1
push "monomessenger"
text_equal
add
jz alias6
push "mono"
print
halt
alias6:
# editions
load 1
push "nuapps"
text_equal
jz alias7
push "editions"
print
halt
alias7:
# studio
load 1
push "studio"
text_equal
load 1
push "nustudio"
text_equal
add
jz alias8
push "studio"
print
halt
alias8:
# symbols
load 1
push "nusymbols"
text_equal
load 1
push "symbols"
text_equal
add
jz alias9
push "symbols"
print
halt
alias9:
# games
load 1
push "games"
text_equal
load 1
push "mygames"
text_equal
add
jz alias10
push "games"
print
halt
alias10:
# apps
load 1
push "allapps"
text_equal
load 1
push "apps"
text_equal
add
jz alias11
push "apps"
print
halt
alias11:
# android
load 1
push "settings"
text_equal
load 1
push "androidsettings"
text_equal
add
jz alias12
push "android"
print
halt
alias12:
# player
load 1
push "mymusic"
text_equal
load 1
push "music"
text_equal
add
load 1
push "musicplayer"
text_equal
add
load 1
push "myplayer"
text_equal
add
jz alias13
push "player"
print
halt
alias13:
# pages
load 1
push "apppages"
text_equal
load 1
push "pages"
text_equal
add
jz alias14
push "pages"
print
halt
alias14:
# code
load 1
push "code"
text_equal
load 1
push "codehelp"
text_equal
add
load 1
push "codeassistant"
text_equal
add
load 1
push "codeeditor"
text_equal
add
load 1
push "coding"
text_equal
add
load 1
push "codewithauku"
text_equal
add
load 1
push "writecode"
text_equal
add
load 1
push "nucode"
text_equal
add
jz alias15
push "code"
print
halt
alias15:
push "find"
print
halt

# 2 — Tools. Action, icon name and accessible title for each button.
choices:
load 0
push 2
eq
jz voice
push "routines"
print
push "Switch"
print
push "Routines"
print
push "notes"
print
push "Book"
print
push "My notes"
print
push "player"
print
push "Shamwui"
print
push "Music"
print
push "devices"
print
push "Bluetooth"
print
push "Devices"
print
push "books"
print
push "Book"
print
push "Summaries"
print
push "translate-desk"
print
push "Translate"
print
push "Translate"
print
push "code"
print
push "Studio"
print
push "Code"
print
push "convert-code"
print
push "Switch"
print
push "Convert code"
print
push "oidar"
print
push "Shamwui"
print
push "Oidar"
print
push "peers"
print
push "Globe"
print
push "Other AI"
print
halt

# 3 — Voice review. Input is web mode, character count and low-confidence flag.
voice:
load 0
push 3
eq
jz score
load 3
jz length
push "review"
print
halt
length:
load 1
jz regular
push 300
jump compare
regular:
push 1100
compare:
load 2
lt
jz heard
push "review"
print
halt
heard:
push "accept"
print
halt

# 4 — Score in millionths. A missing embedded score always needs review.
score:
load 0
push 4
eq
jz shortcuts
load 1
push 1000000
gt
jz provided
push 1
print
halt
provided:
load 1
push 0
lt
jz threshold
load 2
print
halt
threshold:
load 2
jz system
push 720000
jump test
system:
push 650000
test:
load 1
gt
print
halt

# 5 — Home page shortcuts.
shortcuts:
load 0
push 5
eq
jz copy
push "auku"
print
push "auku_"
print
push "auku_"
print
push "studio"
print
push "Studio"
print
push "Studio"
print
push "code"
print
push "Learn"
print
push "Code"
print
push "symbols"
print
push "Symbols"
print
push "Symbols"
print
push "player"
print
push "Shamwui"
print
push "Music"
print
push "books"
print
push "Book"
print
push "Summaries"
print
push "translate-desk"
print
push "Translate"
print
push "Translate"
print
push "devices"
print
push "Bluetooth"
print
push "Devices"
print
push "routines"
print
push "Switch"
print
push "Routines"
print
halt

# 6 — Assistant guidance for the active screen.
copy:
load 1
push "help"
text_equal
jz decline
push "Hold Ask auku_ or tap the mic. Try “build a routine to play Oidar then start a timer for twenty minutes”, “news today”, “open Oidar”, “other AI”, “open Camera”, “play jazz”, “next song”, “connect my headphones”, “translate good morning into Spanish”, “summarize a book”, “write code for Fibonacci”, “translate Python to nu_”, “search the web for Saturn” or “show my games”. Change online access in Voice & search."
print
halt
decline:
load 1
push "decline"
text_equal
jz intro
push "You can ask for a text or email draft in Routines. I don’t read your messages or send them for you. Say “open Mono” to open your messages."
print
halt
intro:
push "Try “news today” or “build a routine”."
print
halt
