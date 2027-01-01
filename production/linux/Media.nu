# A rehearsal stays private. A media build gets a separate launch test.
# @input sources
push 0
jz input_error
# @input offline
push 0
jz guest_error
# @input policies
push 0
jz policy_error
# @input trace
push 0
jz trace_error
# @input clock
push 0
jz installer_error
# @input guard
push 0
jz guard_error
# @input tools
push 0
jz tools_error
# @input games
push 0
jz games_error
# @input media
push 0
jz rehearsal
# @input hybrid
push 0
jz boot_error
# @input readback
push 0
jz transport_error
push "test-installer"
print
halt
input_error:
push "verify-sources"
print
halt
guest_error:
push "isolate-guest"
print
halt
policy_error:
push "restore-policies"
print
halt
trace_error:
push "rebuild-verified-trace"
print
halt
installer_error:
push "repair-clock"
print
halt
guard_error:
push "review-scanner"
print
halt
tools_error:
push "preserve-tools"
print
halt
games_error:
push "inspect-games"
print
halt
rehearsal:
push "fixture-only"
print
halt
boot_error:
push "repair-boot"
print
halt
transport_error:
push "check-image"
print
halt
