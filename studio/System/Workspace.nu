# nu_ OS   /   desktop, dock and system applications
# @input live
push 1
store 0
push "[session]"
print
load 0
jz local
push "Live"
print
push "Live session   /   Changes are temporary"
print
push "Install nu_ OS"
print
jump dock
local:
push "Local"
print
push "Your Linux workspace"
print
push "Browse symbols"
print

dock:
push "[dock]"
print
push "Files"
print
push "Browser"
print
push "Terminal"
print
push "Writer"
print
push "Settings"
print
push "All apps"
print

# Visible Home shortcuts, in reading order
push "[quick]"
print
push "Studio"
print
push "Create"
print
push "Games"
print
push "nu_ Files"
print
push "Oidar"
print
push "nu_ Guard"
print
push "Firefox"
print

push "[Desktop]"
print
push "Settings"
print
push "Network"
print
push "Display"
print
push "Audio"
print
push "Task manager"
print
push "Disks"
print

push "[Software & files]"
print
push "Software"
print
push "Updates"
print
push "Backups"
print
push "Passwords"
print
push "Files"
print
push "Terminal"
print

push "[Applications]"
print
push "Browser"
print
push "Text editor"
print
push "Writer"
print
push "Calc"
print
push "Music & video"
print
push "Calculator"
print
halt
