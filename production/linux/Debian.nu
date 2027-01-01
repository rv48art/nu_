# Release decisions for the desktop package supplied on Debian and Raspberry Pi.
# @input trusted
push 0
jz review
# @input architecture
push 0
jz wrong
# @input archive
push 0
jz invalid
# @input files
push 0
jz changed
# @input engine
push 0
jz services
# @input scripts
push 0
jz services
# @input native
push 0
jz test
# @input desktop
push 0
jz apps
push "lab-checked"
print
halt
review:
push "check-source"
print
halt
wrong:
push "check-architecture"
print
halt
invalid:
push "check-archive"
print
halt
changed:
push "review-files"
print
halt
services:
push "review-guard"
print
halt
test:
push "needs-install-test"
print
halt
apps:
push "check-apps"
print
halt
