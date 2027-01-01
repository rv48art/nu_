# Command names for the private Linux test machine. Only the single online
# maintenance phase can use the five operations at the end of the list.
push "netroute|ip -brief address"
print
push "routes|ip route show"
print
push "netview|nmcli -t general status"
print
push "timecheck|timedatectl timesync-status"
print
push "timeservice|systemctl is-active systemd-timesyncd"
print
push "timejournal|sudo journalctl -b -u systemd-timesyncd --no-pager -n 8"
print
push "mediaunits|systemctl --user is-active pipewire pulseaudio"
print
push "mediainfo|pw-cli info 0"
print
push "appversion|nu_ --version"
print
push "fullcheck|sudo nu-guard --strict"
print
push "inspectguard|nu-guard --status"
print
push "servicestate|systemctl is-active nu-engine.timer nu-signatures.timer"
print
push "enjournal|sudo journalctl -b -u nu-engine --no-pager -n 12"
print
push "avjournal|sudo journalctl -b -u nu-signatures --no-pager -n 12"
print
push "updateslist|apt list --upgradable"
print
push "upgradeplan|apt-get -s upgrade"
print
push "aptaudit|sudo dpkg --audit"
print
push "aptlog|sudo tail -n 12 /var/log/apt/history.log"
print
push "updatelog|sudo journalctl -b -u apt-daily-upgrade --no-pager -n 8"
print
push "sourceslist|cat /etc/apt/sources.list"
print
push "scanhome|nu-guard /home/nucheck"
print
push "hotspot|sudo aa-status --enabled"
print
push "needrestart|ls -l /run/reboot-required"
print
push "label|cat /etc/issue"
print
push "timerscheck|systemctl list-timers nu-engine.timer nu-signatures.timer --no-pager"
print
push "firmware|mokutil --sb-state"
print
push "doneonline|systemctl reboot"
print
push "aptrefresh|sudo apt-get -o APT::Update::Error-Mode=any update"
print
push "applypatches|sudo apt-get upgrade"
print
push "avrefresh|sudo nu-guard --update"
print
push "acceptupdate|y"
print
halt
