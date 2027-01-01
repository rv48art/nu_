# Fixed inputs on an offline Linux test machine. Use no user files or network.
push "startsetup|calamares-install-debian"
print
push "drives|lsblk -o NAME,TYPE,SIZE,RO,SERIAL"
print
push "rootdisk|findmnt -no SOURCE,FSTYPE,OPTIONS /"
print
push "status|lsblk -o NAME,TYPE,FSTYPE,SIZE,MOUNTPOINTS"
print
push "profile|id -un"
print
push "poweroff|systemctl poweroff"
print
push "systemstatus|systemctl is-system-running"
print
push "guardlive|systemctl is-active clamav-freshclam nftables apparmor"
print
push "sound|aplay -l"
print
push "testvideo|ffmpeg -v error -n -f lavfi -i testsrc2=s=480x270:r=12 -t 45 -an -c:v mpeg4 /tmp/check.mp4"
print
push "testaudio|ffmpeg -v error -n -f lavfi -i anullsrc=r=44100:cl=mono -t 45 /tmp/quiet.wav"
print
push "testfiles|ls -l /tmp/check.mp4 /tmp/quiet.wav"
print
push "clip|/tmp/check.mp4"
print
push "quiet|/tmp/quiet.wav"
print
push "codeprompt|Write code for Fibonacci 10"
print
push "offline|what is 8 times 6"
print
push "fb|Write nu_ code to print 12 plus 7"
print
push "seeffmpeg|ffmpeg -version"
print
push "editors|which gimp inkscape krita godot3 blender kdenlive audacity"
print
push "icons|xdg-mime query default text/html"
print
push "toolhelp|nu_ --help"
print
push "rightnow|date -u"
print
push "memory|free -h"
print
push "path|pwd"
print
push "installname|nucheck"
print
push "testhost|nulab"
print
push "verifyboot|mokutil --sb-state"
print
push "showfiles|ls -1 /usr/lib/nu-os/studio/Programs"
print
push "soundserver|pactl info"
print
push "showvideo|ffprobe -v error -show_entries stream=codec_name,width,height,duration /tmp/check.mp4"
print
push "showaudio|ffprobe -v error -show_entries stream=codec_name,sample_rate,channels,duration /tmp/quiet.wav"
print
push "verified|sudo nu-verify --strict"
print
push "verifier|sudo nu-verify"
print
push "newvm|Nu Lab"
print
push "confirmtools|which nu-verify ffmpeg ffprobe"
print
push "deblist|dpkg-query -W nu-os-workspace"
print
push "inputcheck|echo nucheck"
print
push "clock|timedatectl"
print
halt
