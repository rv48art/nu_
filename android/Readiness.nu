# nu_ OS • Android emulator plan
# Each input represents independently reviewed evidence for a milestone.
# Defaults refer to the full AOSP source release. Preview only. No shell or file access.
# @input builder
push 0
push 1
eq
jz need_builder
# @input reference
push 0
push 1
eq
jz need_reference
# @input product
push 0
push 1
eq
jz need_product
# @input home
push 0
push 1
eq
jz need_home
# @input runtime
push 0
push 1
eq
jz need_runtime
# @input windows
push 0
push 1
eq
jz need_windows
# @input security
push 0
push 1
eq
jz need_security
# @input updates
push 0
push 1
eq
jz need_updates
push "All eight milestones have recorded evidence. Conduct final release review."
print
halt

need_builder:
push "Next 1/8  Build machine"
print
halt

need_reference:
push "Next 2/8  Stock Android boot"
print
halt

need_product:
push "Next 3/8  nu_ system image"
print
halt

need_home:
push "Next 4/8  Home and settings"
print
halt

need_runtime:
push "Next 5/8  nu_ on Android"
print
halt

need_windows:
push "Next 6/8  Windows emulator delivery"
print
halt

need_security:
push "Next 7/8  Protected release build"
print
halt

need_updates:
push "Next 8/8  Update and recovery"
print
halt
