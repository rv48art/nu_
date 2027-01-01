# SPDX-License-Identifier: GPL-3.0-or-later
# News for auku_. Questions and topic filters stay on the device.
# English word classes for the assistant and for the desktop shell.
# @terms 1 news headline headlines briefing bulletin
# @terms 2 give show read tell find get bring fetch check open say share play display list search pull refresh
# @terms 3 latest today todays now current recent breaking morning evening new daily live international global world top front page stories updates all major big most interesting worldwide popular tonight
# @terms 4 what whats which any
# @terms 5 happening happened going
# @terms 6 the for me us is are on of around in a an s please from about some out there to and right can could will would you your with this up been how do i we want hear like
# @terms 7 sport sports football soccer
# @terms 8 technology tech
# @terms 9 business economy finance financial
# @terms 10 science
# @terms 11 health
# @terms 12 entertainment culture arts
# @terms 13 uk britain british
# @terms 14 usa american
# @terms 15 africa african
# 0. First significant class, news noun, explicit request, current word,
# activity, interrogative, category, non-news action, length, topic words.
load 0
push 0
eq
jz score
load 8
load 9
push 32
gt
add
jz recognize
jump decline
recognize:
load 2
jz activity
load 1
push 1
eq
load 3
add
load 6
add
load 4
add
load 7
add
load 10
push 3
lt
add
jz decline
jump accept
activity:
load 6
load 5
mul
load 4
load 7
add
mul
jz decline
accept:
load 7
push 0
push 9
clamp
print
halt
decline:
push -1
print
halt

# 1. Rank dated reports by freshness. Reject times over ten minutes ahead
# of the phone, headlines older than three days and unmatched topics.
# Inputs are signed age in minutes, matching terms and requested terms.
score:
load 0
push 1
eq
jz source
load 1
push -10
lt
load 1
push 4320
gt
add
load 3
push 0
gt
load 2
push 0
eq
mul
add
jz rank
push -1
print
halt
rank:
load 2
push 5000
mul
push 4320
add
load 1
push 0
max2
sub
print
halt

# 2. Choose a fixed set of publisher feeds, never a URL from a question.
# The host maps publisher and topic numbers to constant HTTPS endpoints.
source:
load 0
push 2
eq
jz mix
push 0
print
load 1
push 0
eq
jz special
push 1
print
push 2
print
push 3
print
halt
special:
load 1
push 7
eq
jz us
push 1
print
halt
us:
load 1
push 8
eq
jz others
push 2
print
halt
others:
load 1
push 9
eq
jz guardian
push 3
print
halt
guardian:
push 1
print
halt

# 3. Broad requests lead with one headline per available publisher.
# A specific filter keeps relevance as the first criterion.
mix:
load 1
push 0
eq
load 2
push 0
eq
mul
print
halt
