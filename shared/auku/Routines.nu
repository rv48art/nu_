# SPDX-License-Identifier: GPL-3.0-or-later
# auku_ / Routines.nu
# Event 0 returns the installed action vocabulary. A leading = means
# match the entire phrase. Other entries match a complete word prefix.
# A routine program emits printable instructions, never Android intents.
load 0
push 0
eq
jz emit
push "timer"
print
push "Timer"
print
push "clock"
print
push "Clock starts a countdown"
print
push "set a timer for|start a timer for|set timer for|start timer for|start a timer|set a timer|timer for|timer|count down|countdown"
print
push "alarm"
print
push "Alarm"
print
push "clock"
print
push "Clock sets an alarm"
print
push "set an alarm for|set an alarm at|set alarm for|wake me up at|wake me at|set alarm|alarm for|alarm at|alarm"
print
push "oidar"
print
push "Play in Oidar"
print
push "oidar"
print
push "Start the station or title in Oidar"
print
push "play on oidar|play in oidar|play oidar station|play oidar|play rv48|play station|listen to oidar|play my radio|play the radio|play radio"
print
push "media"
print
push "Music control"
print
push "direct"
print
push "Send a command to the active player"
print
push "=pause music|=pause playback|=pause|=resume music|=resume playback|=resume|=next|=next song|=next track|=skip song|=previous track|=previous song|=previous|=stop playback|=stop music"
print
push "open"
print
push "Open app"
print
push "open"
print
push "Launch an installed app"
print
push "open my|launch my|open the|launch the|open|launch|start|go to app"
print
push "shortcut"
print
push "App shortcut"
print
push "shortcut"
print
push "Review an app’s own action"
print
push "app shortcut|use shortcut|run shortcut|shortcut"
print
push "maps"
print
push "Maps"
print
push "handoff"
print
push "Look up a place in Maps"
print
push "navigate to|take me to|directions to|get directions to|map of|find directions to|show directions to|show map of|look up directions to|map"
print
push "sms"
print
push "Text draft"
print
push "handoff"
print
push "Choose a recipient and send in Messages"
print
push "draft a text saying|draft a message saying|write a text saying|prepare a message saying|draft a text|draft a message|draft sms|draft text|text draft|sms draft|compose text|compose sms"
print
push "email"
print
push "Email draft"
print
push "handoff"
print
push "Choose a recipient and send in Mail"
print
push "draft an email saying|write an email saying|draft an email|draft email|email draft|compose email|write an email"
print
push "share"
print
push "Share text"
print
push "handoff"
print
push "Pick the app and recipient yourself"
print
push "share the text|share text|share a message|share"
print
push "dial"
print
push "Dial pad"
print
push "handoff"
print
push "Fill a number without calling"
print
push "open dial pad for|dial number|dial"
print
push "calendar"
print
push "Calendar draft"
print
push "handoff"
print
push "Set the date and confirm in your calendar"
print
push "create calendar event|add a calendar event|calendar event|add an event|calendar draft|calendar"
print
push "song"
print
push "Find music"
print
push "handoff"
print
push "Search in your music app"
print
push "play music by|play a song by|play song|play music|listen to|play"
print
push "search"
print
push "Web search"
print
push "handoff"
print
push "Send a query to the selected search app"
print
push "search the web for|search for|search web for|web search|look up"
print
push "news"
print
push "Headlines"
print
push "news"
print
push "Read public headlines in auku_"
print
push "=latest news|=news|=headlines|=show me the news|=open the news|=open news|=show news|=today's news|=show headlines|=the news|=check the news|=get the news|=read the news"
print
push "panel"
print
push "Device settings"
print
push "open"
print
push "Choose a device in Android"
print
push "=open bluetooth|=bluetooth|=bluetooth settings|=connect bluetooth|=open wi-fi|=open wifi|=wi-fi|=wifi|=wifi settings|=volume controls|=volume|=open sound settings|=cast|=cast screen"
print
push "note"
print
push "Private note"
print
push "direct"
print
push "Save a note in auku_ on this phone"
print
push "note down|save a note saying|write a note saying|save a note|take a note|make a note|remember that|note"
print
push "show"
print
push "Show text"
print
push "direct"
print
push "Display a reminder during this run"
print
push "show the text|show text|display|show me|show"
print
push "time"
print
push "Local time"
print
push "direct"
print
push "Show the current local date and time"
print
push "=show the time|=what time is it|=time|=check the time|=show time|=tell me the time|=show date|=show the date"
print
halt

# 1. Generate a nu_ instruction pair from a host-quoted literal.
# No user text can be interpolated as an opcode or untranslated quote.
emit:
load 0
push 1
eq
jz review
push "push "
load 1
add
push "\nprint\n"
add
print
halt

# 2. Bound and classify each proposed step. Inputs are action index,
# argument length, validity flag, total steps and a clock parameter.
review:
load 0
push 2
eq
jz run
load 3
load 4
push 0
gt
mul
load 4
push 8
le
mul
load 2
push 0
ge
mul
load 2
push 320
le
mul
jz refuse
load 1
push 0
eq
jz alarm
load 5
push 0
gt
load 5
push 86400
lt
mul
jz refuse
jump kinds
alarm:
load 1
push 1
eq
jz kinds
load 5
push 0
ge
load 5
push 1440
lt
mul
jz refuse
kinds:
kind_0:
load 1
push 0
eq
jz kind_1
push "clock"
print
halt
kind_1:
load 1
push 1
eq
jz kind_2
push "clock"
print
halt
kind_2:
load 1
push 2
eq
jz kind_3
push "oidar"
print
halt
kind_3:
load 1
push 3
eq
jz kind_4
push "direct"
print
halt
kind_4:
load 1
push 4
eq
jz kind_5
push "open"
print
halt
kind_5:
load 1
push 5
eq
jz kind_6
push "shortcut"
print
halt
kind_6:
load 1
push 6
eq
jz kind_7
push "handoff"
print
halt
kind_7:
load 1
push 7
eq
jz kind_8
push "handoff"
print
halt
kind_8:
load 1
push 8
eq
jz kind_9
push "handoff"
print
halt
kind_9:
load 1
push 9
eq
jz kind_10
push "handoff"
print
halt
kind_10:
load 1
push 10
eq
jz kind_11
push "handoff"
print
halt
kind_11:
load 1
push 11
eq
jz kind_12
push "handoff"
print
halt
kind_12:
load 1
push 12
eq
jz kind_13
push "handoff"
print
halt
kind_13:
load 1
push 13
eq
jz kind_14
push "handoff"
print
halt
kind_14:
load 1
push 14
eq
jz kind_15
push "news"
print
halt
kind_15:
load 1
push 15
eq
jz kind_16
push "open"
print
halt
kind_16:
load 1
push 16
eq
jz kind_17
push "direct"
print
halt
kind_17:
load 1
push 17
eq
jz kind_18
push "direct"
print
halt
kind_18:
load 1
push 18
eq
jz refuse
push "direct"
print
halt
refuse:
push "reject"
print
halt

# 3. Execution state. The coordinator asks again after every transition.
# Foreground, unlocked, approved, cancelled, next, count, policy,
# available, this handoff separately confirmed, age in seconds.
run:
load 0
push 3
eq
jz entry
load 4
load 10
push 900
gt
add
load 5
push 0
lt
add
load 6
push 8
gt
add
jz active
push "stop"
print
halt
active:
load 1
load 2
mul
jz wait
load 3
jz preview
load 5
load 6
ge
jz inspect
push "done"
print
halt
inspect:
load 8
jz missing
load 7
push "handoff"
text_equal
load 7
push "shortcut"
text_equal
add
jz launch
load 9
jz confirm
launch:
load 7
push "reject"
text_equal
jz ok
jump refuse
ok:
push "dispatch"
print
halt
missing:
push "unavailable"
print
halt
confirm:
push "review"
print
halt
wait:
push "pause"
print
halt
preview:
push "preview"
print
halt

# 4. Only a direct request enters this screen. Models never receive
# authority to run a task. They may propose a plain-text draft.
entry:
load 0
push 4
eq
jz template
load 1
jz ordinary
load 2
jz command
push "draft"
print
halt
command:
load 3
jz single
push "saved"
print
halt
single:
load 4
load 5
add
jz ordinary
push "build"
print
halt
ordinary:
push "pass"
print
halt

# 5. On-device writing prompt and portable header.
template:
load 0
push 5
eq
jz refuse
push "Write a short phone routine. Reply with ONLY one plain action per line, up to 8. Use these forms: timer 20 minutes, alarm 07:30, open Camera, play oidar, pause music, resume music, navigate to PLACE, draft a text WORDS, draft email WORDS, share text WORDS, show text WORDS, note WORDS, time, news, bluetooth. Replace uppercase words using only the user's exact details. Never invent apps, messages, numbers or places. Never send or call. If unsupported reply UNSUPPORTED."
print
push "# auku_ · Phone routine\n"
print
push "halt\n"
print
halt
