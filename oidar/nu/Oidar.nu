# SPDX-License-Identifier: GPL-3.0-or-later
# Oidar for nu_ OS. One VM entry per user or player event.
# Device codecs supply duration and elapsed milliseconds. No file or link
# from a feed can submit actions or replace this installed program.
# 0. Main navigation and source pickers (in UI order).
load 0
push 0
eq
jz queue
push "Listen"
print
push "Library"
print
push "Radio"
print
push "Podcasts"
print
push "TV"
print
push "Audio or video"
print
push "Web radio"
print
push "Podcast feed"
print
push "TV channel"
print
push "Playlist"
print
halt

# 1. Queue advance. Size, position, direction (-1, 0 automatic, 1),
# repeat (off, all, one), shuffle flag and a nonnegative entropy sample.
queue:
load 0
push 1
eq
jz seek
load 1
push 1
lt
load 2
push 0
lt
add
load 2
load 1
ge
add
jz can_advance
jump stop
can_advance:
load 3
push 0
eq
load 4
push 2
eq
mul
jz manual
load 2
print
halt
manual:
load 3
push 0
lt
jz forwards
load 2
load 1
add
push 1
sub
load 1
mod
print
halt
forwards:
load 5
load 1
push 1
gt
mul
jz next_item
# Do not replay the current recording on a shuffle step.
load 6
push 0
max2
load 1
push 1
sub
mod
push 1
add
load 2
add
load 1
mod
print
halt
next_item:
load 2
push 1
add
load 1
lt
jz last
load 2
push 1
add
print
halt
last:
load 4
push 0
gt
load 3
push 0
gt
add
jz stop
push 0
print
halt
stop:
push -1
print
halt

# 2. Seek command. Current position, duration, signed delta in ms.
seek:
load 0
push 2
eq
jz remember
load 2
push 0
gt
jz stop
load 1
load 3
add
push 0
load 2
push 1
sub
clamp
print
halt

# 3. Resume points for a finite episode, track or video. Ignore short
# previews, near-complete recordings and live timelines.
remember:
load 0
push 3
eq
jz ident
load 1
push 4000
ge
load 2
load 1
sub
push 10000
gt
mul
load 3
push 0
eq
mul
jz beginning
load 1
print
halt
beginning:
push 0
print
halt

# 4. Optional RV48 announcement after five completed station songs.
# Enabled flag, completed tunes, station index and available messages.
ident:
load 0
push 4
eq
jz accept
load 1
load 2
push 0
gt
mul
load 2
push 5
mod
push 0
eq
mul
load 3
push 0
ge
mul
load 3
push 23
lt
mul
load 4
push 0
gt
mul
jz stop
load 2
push 5
div
push 1
sub
load 4
mod
print
halt

# 5. Source intake. Kind, name length, HTTPS validation, total length,
# source count, updating an existing entry and unsafe text flag.
accept:
load 0
push 5
eq
jz transport
load 1
push 1
lt
load 1
push 4
gt
add
load 2
push 80
gt
add
load 7
add
jz valid_title
push "name"
print
halt
valid_title:
load 3
load 4
push 2048
le
mul
load 4
push 9
gt
mul
jz invalid_url
load 5
push 200
lt
load 6
add
jz limit
load 1
push 2
eq
jz playlist
push "feed"
print
halt
playlist:
load 1
push 4
eq
jz stream
push "playlist"
print
halt
stream:
push "stream"
print
halt
invalid_url:
push "url"
print
halt
limit:
push "limit"
print
halt

# 6. Transport. Phase (idle, preparing, playing, paused, ended, error),
# intent (toggle, play, pause, stop), active queue item flag.
transport:
load 0
push 6
eq
jz progress
load 2
push 3
eq
jz paused
push "stop"
print
halt
paused:
load 3
jz none
load 1
push 2
eq
jz ready
load 2
push 1
eq
jz pause_now
jump none
pause_now:
push "pause"
print
halt
ready:
load 2
push 2
eq
jz resume
jump none
resume:
load 1
push 3
eq
jz prepare
push "resume"
print
halt
prepare:
load 1
push 1
eq
jz restart
jump none
restart:
push "prepare"
print
halt
none:
push "none"
print
halt

# 7. Position in thousandths. Live feeds have no seek control.
progress:
load 0
push 7
eq
jz frequency
load 2
push 0
le
load 3
add
jz percentage
jump stop
percentage:
load 1
push 0
load 2
clamp
push 1000
mul
load 2
div
print
halt

# 8. Pattern for the round Oidar signal mark. Static when paused.
frequency:
load 0
push 8
eq
jz clips
load 1
push 620
div
load 2
push 7
mul
add
push 11
mod
push 3
add
print
halt

# 9. Media file mode. Video flag, podcast flag, seekable flag.
clips:
load 0
push 9
eq
jz timer
load 1
jz audio
push "Video"
print
jump skip
audio:
load 2
jz music
push "Episode"
print
jump skip
music:
push "Audio"
print
skip:
load 3
jz no_skip
load 2
jz normal
push 15000
print
push 30000
print
halt
normal:
push 10000
print
push 10000
print
halt
no_skip:
push 0
print
push 0
print
halt

# 10. Sleep timer. Seconds left and elapsed. Zero means pause now.
timer:
load 0
push 10
eq
jz cover
load 1
push 0
lt
jz wait
jump stop
wait:
load 1
load 2
push 0
max2
sub
push 0
max2
print
halt

# 11. Station layout. Width in dp and system font scale times 100.
cover:
load 0
push 11
eq
jz break_count
load 1
load 2
push 149
mul
push 100
div
push 135
max2
div
push 2
push 5
clamp
print
halt

# 12. Count only natural station endings, never manual skips.
break_count:
load 0
push 12
eq
jz playback_note
load 1
load 2
push 1
eq
load 3
push 0
eq
mul
add
push 0
push 10000000
clamp
print
halt

# 13. Playback status for the desktop transport.
# Input 1 is 0 for stopped, 2 for playing or 3 for paused.
# Input 2 is 0 for idle, 1 for opening, 2 for buffering, 3 for ready,
# 4 for the end of playback or 5 for an invalid source.
playback_note:
load 0
push 13
eq
jz stop
load 2
push 5
eq
jz note_finished
push "Cannot play this source. Check the file, connection or stream format."
print
halt
note_finished:
load 2
push 4
eq
jz note_paused
push "Playback finished."
print
halt
note_paused:
load 1
push 3
eq
jz note_loading
push "Paused."
print
halt
note_loading:
load 2
push 1
eq
jz note_waiting
push "Opening media…"
print
halt
note_waiting:
load 2
push 2
eq
load 1
push 2
eq
mul
jz note_ready
push "Buffering…"
print
halt
note_ready:
push ""
print
halt
