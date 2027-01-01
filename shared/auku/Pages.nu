# SPDX-License-Identifier: GPL-3.0-or-later
# Pages for nu_ Home. All comparisons are local. Android provides launchers,
# declared app categories, game overrides and size. No label leaves the phone.
# Event 0 returns built-in page keys and titles in display order.
# Event 1 receives a game flag, package and Android application category.
# Event 2 receives available width and height in dp and the font scale x 100.
# Event 3 emits half-open page ranges for a group of items.
load 0
push 0
eq
jz classify
push "nu"
print
push "nu_"
print
push "daily"
print
push "Everyday"
print
push "social"
print
push "Connect"
print
push "play"
print
push "Media"
print
push "games"
print
push "Games"
print
push "tools"
print
push "Tools"
print
push "more"
print
push "More apps"
print
halt

classify:
load 0
push 1
eq
jz layout
load 1
jz other
push "games"
print
halt
other:
# nu
load 2
push "art.nu.guard"
text_equal
load 2
push "art.nu.yolk"
text_equal
add
load 2
push "art.nu.globe"
text_equal
add
load 2
push "art.nu.shamwui"
text_equal
add
load 2
push "art.nu.oidar"
text_equal
add
load 2
push "com.mono.messenger"
text_equal
add
load 2
push "studio.shamwui.mobile"
text_equal
add
jz check0
push "nu"
print
halt
check0:
# daily
load 2
push "com.android.dialer"
text_equal
load 2
push "com.google.android.dialer"
text_equal
add
load 2
push "com.android.contacts"
text_equal
add
load 2
push "com.google.android.contacts"
text_equal
add
load 2
push "com.android.chrome"
text_equal
add
load 2
push "com.android.browser"
text_equal
add
load 2
push "org.mozilla.firefox"
text_equal
add
load 2
push "com.android.calendar"
text_equal
add
load 2
push "com.google.android.calendar"
text_equal
add
load 2
push "com.google.android.deskclock"
text_equal
add
load 2
push "com.android.deskclock"
text_equal
add
load 2
push "com.android.camera2"
text_equal
add
load 2
push "com.android.camera"
text_equal
add
load 2
push "com.google.android.GoogleCamera"
text_equal
add
load 2
push "com.google.android.apps.maps"
text_equal
add
load 2
push "com.android.vending"
text_equal
add
load 2
push "org.fdroid.fdroid"
text_equal
add
load 2
push "com.android.documentsui"
text_equal
add
load 2
push "com.google.android.documentsui"
text_equal
add
load 2
push "com.google.android.apps.nbu.files"
text_equal
add
load 2
push "com.android.settings"
text_equal
add
jz check1
push "daily"
print
halt
check1:
# social
load 2
push "com.google.android.gm"
text_equal
load 2
push "com.google.android.apps.messaging"
text_equal
add
load 2
push "com.android.messaging"
text_equal
add
load 2
push "com.android.mms"
text_equal
add
load 2
push "com.whatsapp"
text_equal
add
load 2
push "org.telegram.messenger"
text_equal
add
load 2
push "org.thoughtcrime.securesms"
text_equal
add
load 2
push "com.facebook.katana"
text_equal
add
load 2
push "com.instagram.android"
text_equal
add
load 2
push "com.twitter.android"
text_equal
add
load 2
push "com.google.android.apps.tachyon"
text_equal
add
jz check2
push "social"
print
halt
check2:
# play
load 2
push "com.spotify.music"
text_equal
load 2
push "com.google.android.youtube"
text_equal
add
load 2
push "com.google.android.apps.youtube.music"
text_equal
add
load 2
push "com.google.android.apps.photos"
text_equal
add
load 2
push "com.android.gallery3d"
text_equal
add
load 2
push "com.android.music"
text_equal
add
load 2
push "org.videolan.vlc"
text_equal
add
load 2
push "com.netflix.mediaclient"
text_equal
add
jz check3
push "play"
print
halt
check3:
# tools
load 2
push "com.google.android.calculator"
text_equal
load 2
push "com.android.calculator2"
text_equal
add
load 2
push "com.android.calculator"
text_equal
add
load 2
push "com.google.android.apps.docs"
text_equal
add
load 2
push "com.google.android.keep"
text_equal
add
load 2
push "com.android.soundrecorder"
text_equal
add
load 2
push "com.google.android.tts"
text_equal
add
load 2
push "com.android.providers.downloads.ui"
text_equal
add
load 2
push "com.termux"
text_equal
add
load 2
push "com.android.emulator.multidisplay"
text_equal
add
jz check4
push "tools"
print
halt
check4:
load 3
push 1
ge
load 3
push 3
le
mul
jz chat
push "play"
print
halt
chat:
load 3
push 4
eq
jz productivity
push "social"
print
halt
productivity:
load 3
push 7
eq
load 3
push 8
eq
add
jz maps
push "tools"
print
halt
maps:
load 3
push 6
eq
jz unknown
push "daily"
print
halt
unknown:
push "more"
print
halt

layout:
load 0
push 2
eq
jz paginate
load 1
load 3
push 78
mul
push 100
div
push 76
max2
div
push 2
push 6
clamp
print
load 2
load 3
push 36
mul
push 100
div
push 55
add
div
push 1
push 6
clamp
print
halt

paginate:
load 0
push 3
eq
jz home_grid
push 0
store 8
slices:
load 8
print
load 8
load 2
push 1
max2
add
load 1
min2
store 8
load 8
print
load 8
load 1
lt
jz done
jump slices
done:
halt

# Event 4 returns the column count for pinned shortcuts, then capacity.
# The dock and the page list remain available on small screens.
home_grid:
load 0
push 4
eq
jz home_order
load 1
load 2
push 82
mul
push 100
div
push 76
max2
div
push 2
push 5
clamp
print
push 12
print
halt

# Event 5 moves one position by a signed offset, inside existing pins.
home_order:
load 1
load 2
add
push 0
load 3
push 1
sub
push 0
max2
clamp
print
halt
