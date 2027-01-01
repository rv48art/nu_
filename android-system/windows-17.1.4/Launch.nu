# Windows host profile for the Android phone. The window uses these values directly.
# @slot trial 60
# @input preview
push 0
store @trial
push "nu_ OS"
print
push "Android 17"
print
push "Start phone"
print
push "Check files"
print
push "Settings"
print
push "Switch off"
print
push "Files stay in this virtual phone. Try Phone cache for faster starts."
print
push "Hardware graphics"
print
push "Software graphics"
print
push "720"
print
push "1600"
print
push "267"
print
push "5120"
print
push "16"
print
load @trial
jz release
push "Test build"
print
halt
release:
push "Development   /   5 Nov 2026 patch   /   Test accounts only"
print
halt
