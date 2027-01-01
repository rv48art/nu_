# New Raspberry Pi image only. Keep remote login closed until local opt-in.
# Preserve the Raspberry Pi desktop setup and the board's selected network manager.
push "disable ssh.service"
print
push "disable ssh.socket"
print
push "disable ssh@.service"
print
push "disable wayvnc.service"
print
push "disable vncserver-x11-serviced.service"
print
push "disable xrdp.service"
print
push "disable rsync.service"
print
push "disable rpcbind.socket"
print
push "disable rpcbind.service"
print
push "enable apt-daily.timer"
print
push "enable apt-daily-upgrade.timer"
print
# Run the definition updater in daemon mode only. A second FreshClam process
# can race for the state directory and log lock on the first offline boot.
push "disable clamav-freshclam-once.timer"
print
push "disable clamav-freshclam-once.service"
print
push "enable clamav-freshclam.service"
print
push "enable unattended-upgrades.service"
print
push "ignore *"
print
halt
