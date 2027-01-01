# SPDX-License-Identifier: GPL-3.0-or-later
# auku_ guest skills. Slot 0 holds the complete normalized request.
# Exact phrases suggest an action. Only a separate tap can open an app.
test0:
load 0
push "terminal"
text_equal
load 0
push "shell"
text_equal
add
load 0
push "linux terminal"
text_equal
add
load 0
push "command line"
text_equal
add
jz test1
push "term"
print
push "Open Terminal to run Linux commands as nu."
print
halt

test1:
load 0
push "studio"
text_equal
load 0
push "nu_ studio"
text_equal
add
load 0
push "nu studio"
text_equal
add
load 0
push "code"
text_equal
add
load 0
push "write code"
text_equal
add
load 0
push "symbols"
text_equal
add
load 0
push "programming"
text_equal
add
jz test2
push "studio"
print
push "Open nu_ Studio to edit, run and convert a program."
print
halt

test2:
load 0
push "files"
text_equal
load 0
push "my files"
text_equal
add
load 0
push "file manager"
text_equal
add
load 0
push "storage"
text_equal
add
jz test3
push "files"
print
push "Browse files on the private Linux disk."
print
halt

test3:
load 0
push "notes"
text_equal
load 0
push "note"
text_equal
add
load 0
push "write a note"
text_equal
add
load 0
push "take a note"
text_equal
add
jz test4
push "notes"
print
push "Take a note on this Linux disk."
print
halt

test4:
load 0
push "calculator"
text_equal
load 0
push "math"
text_equal
add
load 0
push "calculate"
text_equal
add
jz test5
push "calc"
print
push "Open Calculator. Its arithmetic runs in nu_."
print
halt

test5:
load 0
push "linux"
text_equal
load 0
push "system"
text_equal
add
load 0
push "about"
text_equal
add
load 0
push "memory"
text_equal
add
load 0
push "kernel"
text_equal
add
load 0
push "system info"
text_equal
add
load 0
push "this system"
text_equal
add
load 0
push "what os is this"
text_equal
add
load 0
push "what operating system is this"
text_equal
add
load 0
push "what is running"
text_equal
add
jz test6
push "system"
print
push "See the running kernel, storage and memory."
print
halt

test6:
load 0
push "theme"
text_equal
load 0
push "appearance"
text_equal
add
load 0
push "colour"
text_equal
add
load 0
push "color"
text_equal
add
load 0
push "settings"
text_equal
add
load 0
push "colours"
text_equal
add
load 0
push "colors"
text_equal
add
load 0
push "wallpaper"
text_equal
add
jz test7
push "theme"
print
push "Choose text and control colours."
print
halt

test7:
load 0
push "portal"
text_equal
load 0
push "nu_ portal"
text_equal
add
load 0
push "android"
text_equal
add
load 0
push "back to android"
text_equal
add
load 0
push "return to android"
text_equal
add
load 0
push "exit"
text_equal
add
load 0
push "shutdown"
text_equal
add
load 0
push "shut down"
text_equal
add
load 0
push "power off"
text_equal
add
jz test8
push "portal"
print
push "Save your work and shut Linux down to return to Android."
print
halt

test8:
load 0
push "time"
text_equal
load 0
push "date"
text_equal
add
load 0
push "what time is it"
text_equal
add
load 0
push "what day is it"
text_equal
add
load 0
push "clock"
text_equal
add
load 0
push "today"
text_equal
add
jz test9
push "time"
print
push "Here is the guest clock."
print
halt

test9:
load 0
push "apps"
text_equal
load 0
push "applications"
text_equal
add
load 0
push "all apps"
text_equal
add
load 0
push "show apps"
text_equal
add
jz test10
push "apps"
print
push "These Linux apps are ready to use."
print
halt

test10:
online0:
load 0
push "news"
text_equal
load 0
push "the news"
text_equal
add
load 0
push "today's news"
text_equal
add
load 0
push "latest news"
text_equal
add
load 0
push "headlines"
text_equal
add
load 0
push "world news"
text_equal
add
jz online1
push "news"
print
push "Read the latest BBC World headlines over HTTPS."
print
halt

online1:
load 0
push "internet"
text_equal
load 0
push "web"
text_equal
add
load 0
push "browser"
text_equal
add
load 0
push "search"
text_equal
add
load 0
push "search the web"
text_equal
add
load 0
push "go online"
text_equal
add
jz online2
push "web"
print
push "Read an HTTPS page or search Wikipedia in Linux."
print
halt

online2:
load 0
push "phone"
text_equal
load 0
push "phone apps"
text_equal
add
load 0
push "all apps"
text_equal
add
load 0
push "my apps"
text_equal
add
load 0
push "android apps"
text_equal
add
load 0
push "my phone apps"
text_equal
add
jz online3
push "phone"
print
push "Choose an app from your phone. Open Portal again to resume Linux."
print
halt

online3:
load 0
push "games"
text_equal
load 0
push "my games"
text_equal
add
load 0
push "play games"
text_equal
add
load 0
push "android games"
text_equal
add
jz online4
push "games"
print
push "Pick a game on your phone. Your saves stay with the Android app."
print
halt

online4:
load 0
push "nu_ guard"
text_equal
load 0
push "guard"
text_equal
add
load 0
push "antivirus"
text_equal
add
load 0
push "security"
text_equal
add
load 0
push "scan"
text_equal
add
jz online5
push "guard"
print
push "Check Linux system files or open nu_ Guard on your phone."
print
halt

online5:
load 0
push "oidar"
text_equal
load 0
push "radio"
text_equal
add
load 0
push "play music"
text_equal
add
load 0
push "music"
text_equal
add
load 0
push "podcasts"
text_equal
add
jz online6
push "oidar"
print
push "Open the Android player for music, podcasts, TV and radio."
print
halt

online6:
load 0
push "auku"
text_equal
load 0
push "auku_"
text_equal
add
load 0
push "assistant"
text_equal
add
load 0
push "phone assistant"
text_equal
add
load 0
push "voice"
text_equal
add
load 0
push "ask auku_"
text_equal
add
jz skills
push "mobile"
print
push "Use the full auku_ assistant on your phone for voice and device tasks."
print
halt

skills:
load 0
push "help"
text_equal
add
load 0
push "what can you do"
text_equal
add
load 0
push "hi"
text_equal
add
load 0
push "hello"
text_equal
add
load 0
push "hey"
text_equal
add
load 0
push "who are you"
text_equal
add
load 0
push "who are you auku_"
text_equal
add
jz test11
push "help"
print
push "I can find apps and games, fetch the news, search Wikipedia and help with nu_ code. Try web, Oidar or Guard."
print
halt

test11:
load 0
push "example"
text_equal
load 0
push "how do i code"
text_equal
add
load 0
push "teach me nu_"
text_equal
add
load 0
push "what is nu_"
text_equal
add
load 0
push "how do i write code"
text_equal
add
load 0
push "learn nu_"
text_equal
add
load 0
push "hello world"
text_equal
add
load 0
push "teach me nu"
text_equal
add
load 0
push "nu_"
text_equal
add
jz test12
push "example"
print
push "Run the example in Studio. Two push instructions put 6 and 7 on the stack. The mul instruction multiplies them and print shows 42."
print
halt
test12:
push "help"
print
push "Try 'news', 'phone apps', 'games', 'time' or 'teach me nu_'. For more help, tap Phone assistant."
print
halt
