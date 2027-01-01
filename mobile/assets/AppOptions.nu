# Rows of icon, title, explanation and action for the current Android user.
# Only the Android bridge can ask the system for an uninstall confirmation.
push "Delete"
print
push "Delete"
print
# @input removable
push 0
jz protected
push "Review uninstall in Android"
print
push "confirm"
print
jump shortcut
protected:
# @input built_in
push 1
jz managed
push "Preinstalled app"
print
jump locked
managed:
push "Unavailable for this profile"
print
locked:
push "locked"
print
shortcut:
push "Home"
print
push "Home screen"
print
# @input pinned
push 0
jz available
push "Remove shortcut"
print
push "unpin"
print
jump details
available:
# @input room
push 0
jz crowded
push "Add shortcut"
print
push "pin"
print
jump details
crowded:
push "Full · manage shortcuts"
print
push "arrange"
print
details:
push "Info"
print
push "Information"
print
push "Storage, permissions and more"
print
push "info"
print
halt
