# Settings descriptions appear alongside the chosen options in the live VM window.
# @input hardware
push 0
jz open
push "Adds device firmware for more PCs. Includes third-party licences."
print
jump firmware
open:
push "Start here for a virtual machine. Includes the full nu_ desktop."
print
firmware:
# @input secure
push 1
jz fast
push "Checks the signed boot chain. Allow several minutes for startup."
print
jump network
fast:
push "Uses Windows Hypervisor Platform. Secure Boot will be off."
print
network:
# @input online
push 0
jz disconnected
push "Apps can connect through Windows. No ports are forwarded."
print
jump audio
disconnected:
push "No guest network adapter. auku_ can still write code locally."
print
audio:
# @input muted
push 0
jz audible
push "The guest stays silent. Windows volume stays unchanged."
print
halt
audible:
push "Play through Windows speakers or headphones. No microphone."
print
halt
