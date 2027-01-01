# Guard service update for the Debian 13 desktop and the 64-bit Pi card.
# This policy belongs to the package builder. It never requests privileges.
push "2.1~rc3-1"
print
push "2.1~rc3-2"
print
push "usr/lib/systemd/system/nu-guard-engine.service"
print
push "ConditionFileIsExecutable=/usr/bin/python3"
print
push "amd64"
print
push "arm64"
print
push "nu-guard-engine.timer"
print
halt
