# nu_ OS   /   startup policy
# The first group is needed by live and installed systems.
# @input installed
push 0
store 0
push "enable nftables.service"
print
push "enable apparmor.service"
print
push "enable apt-daily.timer"
print
push "enable apt-daily-upgrade.timer"
print
push "enable unattended-upgrades.service"
print
push "enable nu-scanner.service"
print
push "enable nu-watch.service"
print
push "enable nu-signatures.timer"
print
push "enable nu-engine.timer"
print
push "enable nu-guard.socket"
print
load 0
jz initial
halt

# These features can be turned on later by the owner.
initial:
push "avahi-daemon.socket"
push "avahi-daemon.service"
push "cups.service"
push "cups.socket"
push "cups.path"
push "cups-browsed.service"
push "ModemManager.service"
push "bluetooth.service"
array 8
store 1
push 0
store 2
each:
push "disable "
load 1
load 2
index
add
print
load 2
push 1
add
store 2
load 2
load 1
len
lt
jz done
jump each
done:
halt
