# nu_ OS   /   explain the first system condition that needs attention
# @input live
push 0
store 0
# @input firewall
push "Active"
store 1
# @input apparmor
push "Active"
store 2
# @input updates
push "Enabled"
store 3
# @input secure
push "On"
store 4

load 1
push "Active"
text_equal
jz firewall
load 2
push "Active"
text_equal
jz apparmor
load 0
jz installed
push "Live changes disappear at shutdown. Install to keep your files and receive updates."
print
halt
installed:
load 3
push "Enabled"
text_equal
jz updates
load 4
push "On"
text_equal
jz firmware
push "Secure Boot is on. Check firewall rules and enforced profiles with sudo nu-verify."
print
halt
firmware:
push "Secure Boot is not confirmed. Check UEFI settings. Run nu-verify for system checks."
print
halt
firewall:
push "Firewall activity is unconfirmed. Keep networking off and check sudo nu-verify."
print
halt
apparmor:
push "AppArmor activity is unconfirmed. Run sudo nu-verify to check loaded profiles."
print
halt
updates:
push "Automatic updates are unconfirmed. Check the update timer and run Updates."
print
halt
