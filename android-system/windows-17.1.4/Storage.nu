# Select one verified local source for this private emulator.
# @input full
push 0
jz check_apps
push "full"
print
halt
check_apps:
# @input apps
push 0
jz check_startup
push "apps"
print
halt
check_startup:
# @input startup
push 0
jz original
push "startup"
print
halt
original:
push "original"
print
halt
