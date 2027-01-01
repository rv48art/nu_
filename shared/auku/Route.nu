# SPDX-License-Identifier: GPL-3.0-or-later
# auku_ · direct user commands, nu_ 1.0.89
# Input slots 0..3 hold the first four word ids. Slot 4 counts words.
# Missing words have id 0, unrecognized words have id -1.
# Slots 5..7 hold counts of Bluetooth, Cast and Wi-Fi terms.
# Outputs are an action name and the number of words before its argument.
# @word 1 open launch start
# @word 2 play
# @word 3 music audio tunes
# @word 4 resume continue unpause
# @word 5 pause
# @word 6 stop
# @word 7 next skip
# @word 8 previous back
# @word 9 song track
# @word 10 connect pair
# @word 11 bluetooth headphones earbuds speaker speakers headset airpods buds watch earphones
# @word 12 cast chromecast tv television mirror
# @word 13 wifi internet network
# @word 14 device devices connections
# @word 15 translate translation interpreter
# @word 16 summarize summarise summary summarizebook
# @word 17 book books document documents article epub pdf
# @word 18 search
# @word 19 web online
# @word 20 the
# @word 21 for
# @word 22 look
# @word 23 up
# @word 24 what who why when where how which what's who's when's where's how's explain define
# @word 25 is are
# @word 26 time
# @word 27 date
# @word 28 read
# @word 29 aloud
# @word 30 answer response
# @word 31 send text textmessage sms call message email delete pay buy install uninstall unlock purchase erase
# @word 32 my
# @word 33 choose pick
# @word 34 file
# @word 35 from
# @word 36 a
# @word 37 tell
# @word 38 me
# @word 39 about
# @word 40 on
# @word 41 settings controls
# @word 42 that
# @word 43 last
# @word 44 it
# @word 45 find
# @word 46 go
# @word 47 to
# @word 48 using
# @word 49 get
# @word 50 say
# @word 51 again
# @word 52 at
# @word 53 this
# @word 54 local
# @word 55 player
# @word 56 please
# @word 57 much
# @word 58 all
# @word 59 volume
# @word 60 silent
# @word 61 more
# @word 62 encyclopedia
# @word 63 news
# @word 64 scan
# @word 65 guard
# @word 66 games
# @word 67 virus
# @word 68 today
# @word 69 current
# @word 70 close quit
# @word 71 code coding program programs function script snippet compiler
# @word 72 write generate create draft build make
# @word 73 help
# @word 74 convert port transpile
# @word 75 python python3 javascript js nu_ nu nus
# @word 76 fix debug repair check
# @word 77 with some
# @word 78 source computer sample example
# @word 79 into
# @word 80 in

# Keep privileged or irreversible requests out of model chat.
load 0
push 31
eq
jz coding
jump deny
# Route source code before other languages. Never auto-send it to the web.
coding:
load 0
push 71
eq
jz convert_code
push "write-code"
jump after_one
convert_code:
load 0
push 15
eq
load 0
push 74
eq
add
jz write_code
load 1
push 71
eq
load 1
push 75
eq
add
load 1
push 78
eq
load 2
push 71
eq
mul
add
load 1
push 53
eq
load 1
push 32
eq
add
load 1
push 36
eq
add
load 2
push 71
eq
load 2
push 75
eq
add
mul
add
jz write_code
push "convert-code"
jump end
write_code:
load 0
push 72
eq
jz help_code
load 1
push 71
eq
jz longer_code
push "write-code"
jump after_two
longer_code:
load 1
push 75
eq
load 2
push 71
eq
add
load 2
push 75
eq
add
load 3
push 71
eq
add
load 3
push 75
eq
add
jz help_code
push "write-code"
jump after_one
help_code:
load 0
push 73
eq
jz fix_code
load 1
push 71
eq
load 2
push 71
eq
add
load 3
push 71
eq
add
load 2
push 75
eq
add
load 3
push 75
eq
add
jz fix_code
push "write-code"
jump end
fix_code:
load 0
push 76
eq
load 0
push 24
eq
add
jz reading
load 1
push 71
eq
load 2
push 71
eq
add
load 1
push 75
eq
add
load 2
push 75
eq
add
load 3
push 71
eq
add
jz reading
load 0
push 76
eq
jz explain_code
push "fix-code"
jump end
explain_code:
push "explain-code"
jump end
reading:
load 0
push 28
eq
jz books
load 1
push 32
eq
jz speak
jump deny
speak:
load 1
push 29
eq
load 1
push 30
eq
add
load 1
push 42
eq
add
load 1
push 44
eq
add
load 1
push 43
eq
add
jz books
push "speak"
jump end
books:
load 0
push 16
eq
load 0
push 28
eq
load 1
push 17
eq
mul
add
jz translation
push "summary"
jump after_one
translation:
load 0
push 15
eq
jz transport
push "translate"
jump after_one

transport:
load 0
push 2
eq
jz transport_key
load 4
push 1
eq
jz has_title
jump play
has_title:
# Play the next song, play previous track, play next.
load 4
push 2
eq
load 4
push 3
eq
load 2
push 9
eq
mul
add
jz longer_skip
load 1
store 11
jump maybe_skip
longer_skip:
load 4
push 4
eq
load 1
push 20
eq
mul
load 3
push 9
eq
mul
jz ordinary_title
load 2
store 11
maybe_skip:
load 11
push 7
eq
jz previous_title
push "next"
jump end
previous_title:
load 11
push 8
eq
jz ordinary_title
push "previous"
jump end
ordinary_title:
load 1
push 3
eq
load 4
push 2
eq
mul
load 1
push 32
eq
load 2
push 3
eq
mul
load 4
push 3
eq
mul
add
jz play_file
play:
push "play"
jump end
play_file:
load 1
push 34
eq
load 1
push 54
eq
load 2
push 3
eq
mul
add
jz by_title
jump pick
by_title:
push "song"
load 1
push 20
eq
load 2
push 9
eq
mul
load 4
push 3
gt
mul
jz after_one
jump after_three

transport_key:
load 0
push 33
eq
load 1
push 36
eq
load 2
push 34
eq
mul
load 1
push 3
eq
add
load 1
push 9
eq
add
load 1
push 34
eq
add
mul
jz exact_media
pick:
push "file"
jump end
exact_media:
load 0
push 4
ge
load 0
push 8
le
mul
jz tool
load 4
push 1
eq
load 4
push 2
eq
load 1
push 3
eq
load 1
push 9
eq
add
mul
add
load 4
push 3
eq
load 1
push 20
eq
mul
load 2
push 9
eq
load 2
push 3
eq
add
mul
add
jz chat
push "resume"
push "pause"
push "stop"
push "next"
push "previous"
array 5
load 0
push 4
sub
index
jump end

tool:
load 0
push 3
eq
load 4
push 1
eq
mul
load 1
push 41
eq
load 1
push 55
eq
add
load 0
push 3
eq
mul
load 4
push 2
eq
mul
add
jz devices
push "player"
jump end
devices:
load 0
push 10
eq
load 0
push 11
ge
load 0
push 14
le
mul
load 4
push 1
eq
load 1
push 41
eq
add
mul
add
load 0
push 12
eq
add
load 0
push 1
eq
load 1
push 11
ge
load 1
push 14
le
mul
mul
load 4
push 2
eq
load 4
push 3
eq
load 2
push 41
eq
mul
add
mul
add
jz launch
load 5
push 0
gt
load 6
push 0
gt
add
load 7
push 0
gt
add
push 1
eq
jz list
load 5
jz cast
push "bluetooth"
jump end
cast:
load 6
jz network
push "cast"
jump end
network:
push "wifi"
jump end
list:
push "devices"
jump end

launch:
load 0
push 1
eq
load 4
push 1
gt
mul
jz browser
push "open"
jump after_one
browser:
load 0
push 19
eq
jz find
load 4
push 1
eq
jz web_next
push "web"
jump after_one
web_next:
push "web"
load 1
push 18
eq
jz after_one
load 2
push 21
eq
jz after_two
jump after_three
find:
load 0
push 22
eq
load 1
push 23
eq
mul
jz public_query
push "web"
jump after_two
public_query:
load 0
push 18
eq
jz basic
push "web"
load 1
push 20
eq
load 2
push 19
eq
mul
jz web_for
load 3
push 21
eq
jz after_three
push 4
print_pair:
store 10
print
load 10
print
halt
web_for:
load 1
push 19
eq
jz search_for
load 2
push 21
eq
jz after_two
jump after_three
search_for:
load 1
push 21
eq
jz after_one
jump after_two
basic:
load 0
push 24
eq
load 0
push 37
eq
load 1
push 38
eq
mul
load 2
push 39
eq
mul
add
jz chat
push "knowledge"
jump end
deny:
push "decline"
jump end
chat:
push "chat"
end:
push 0
jump print_pair
after_one:
push 1
jump print_pair
after_two:
push 2
jump print_pair
after_three:
push 3
jump print_pair
