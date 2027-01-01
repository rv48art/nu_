# nu_ Guard / desktop state, checked using evidence from the local system
# @input engine
push 0
jz engine_missing
# @input definitions
push 0
jz db_missing
# @input recent
push 0
jz stale
# @input refresh
push 0
jz signature_service
# @input updates
push 0
jz package_service
push "On-demand scans ready"
print
halt

engine_missing:
push "Check the ClamAV installation"
print
halt
db_missing:
push "Download the virus definitions before scanning"
print
halt
stale:
push "Refresh the virus definitions"
print
halt
signature_service:
push "Check automatic signature updates"
print
halt
package_service:
push "Check automatic Debian security updates"
print
halt
