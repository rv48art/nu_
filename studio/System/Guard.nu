# nu_ OS  /  prioritise live observations, never apply changes
# A value of 1 means the helper confirmed the condition locally.
# @input live
push 1
jz firewall
push "Live session. Use an encrypted installation for persistent work."
print
halt

firewall:
# @input filter_active
push 0
jz network
# @input profiles
push 0
jz confinement
# @input boot_verified
push 0
jz boot
# @input disk_private
push 0
jz disk
# @input swap_private
push 0
jz swap
# @input updates_enabled
push 0
jz timer
# @input indexes_fresh
push 0
jz refresh
# @input restart_clear
push 0
jz reboot
# @input antivirus
push 0
jz scan
push "These checks passed. Run sudo nu-verify --strict for administrator checks."
print
halt

scan:
push "Open Guard to check the antivirus and confirm updates."
print
halt
network:
push "Keep the network disconnected until the firewall is active."
print
halt
confinement:
push "AppArmor is unconfirmed. Check service and profile status."
print
halt
boot:
push "Use Secure Boot with enrolled firmware. Check the original media first."
print
halt
disk:
push "The root volume needs verified encryption. Back up files before reinstalling."
print
halt
swap:
push "Swap protection needs review. Use encrypted swap or disable swap on disk."
print
halt
timer:
push "Check the automatic security update service and both APT timers."
print
halt
refresh:
push "Update the signed package indexes. Connect to a trusted network first."
print
halt
reboot:
push "Save your work and restart to apply pending updates."
print
halt
