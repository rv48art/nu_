# nu_ Guard  /  generate fixed scanner policies or explain a local status
# @input mode
push "status"
store 0
load 0
push "scanner"
text_equal
jz update
push "# nu_ Guard / local Unix socket only"
print
push "Foreground yes"
print
push "User nuav"
print
push "LocalSocket /run/nu-guard/clamd.sock"
print
push "LocalSocketMode 660"
print
push "FixStaleSocket yes"
print
push "DatabaseDirectory /var/lib/nu-definitions"
print
push "OfficialDatabaseOnly yes"
print
push "SelfCheck 300"
print
push "ConcurrentDatabaseReload no"
print
push "TemporaryDirectory /tmp"
print
push "LogTime yes"
print
push "LogClean no"
print
push "VirusEvent /usr/bin/python3 -IS /usr/lib/nu-os/guard/alerts.py --event"
print
push "AlertExceedsMax yes"
print
push "ExtendedDetectionInfo no"
print
push "MaxThreads 3"
print
push "MaxQueue 18"
print
push "MaxScanTime 90000"
print
push "MaxScanSize 512M"
print
push "MaxFileSize 256M"
print
push "StreamMaxLength 256M"
print
push "MaxFiles 10000"
print
push "MaxRecursion 17"
print
push "Bytecode yes"
print
push "BytecodeSecurity TrustSigned"
print
push "BytecodeUnsigned no"
print
push "ScanArchive yes"
print
push "ScanPE yes"
print
push "ScanELF yes"
print
push "ScanPDF yes"
print
push "ScanOLE2 yes"
print
push "ScanHTML yes"
print
push "ScanMail yes"
print
push "PhishingSignatures yes"
print
push "PhishingScanURLs yes"
print
push "FollowDirectorySymlinks no"
print
push "FollowFileSymlinks no"
print
push "OnAccessIncludePath /home"
print
push "OnAccessIncludePath /media"
print
push "OnAccessExcludeUname nuav"
print
push "OnAccessMaxFileSize 100M"
print
push "OnAccessMaxThreads 3"
print
push "OnAccessPrevention yes"
print
push "OnAccessDenyOnError no"
print
push "OnAccessRetryAttempts 1"
print
halt
update:
load 0
push "update"
text_equal
jz status
push "# Update from the official signature distribution service."
print
push "DatabaseOwner nudb"
print
push "DatabaseDirectory /var/lib/nu-definitions"
print
push "DatabaseMirror database.clamav.net"
print
push "Checks 6"
print
push "ScriptedUpdates yes"
print
push "TestDatabases yes"
print
push "Bytecode yes"
print
push "MaxAttempts 2"
print
push "ConnectTimeout 20"
print
push "ReceiveTimeout 100"
print
push "LogTime yes"
print
halt
status:
load 0
push "status"
text_equal
jz unknown
# @input running
push 0
jz unavailable
# @input watching
push 0
jz inactive
# @input automatic
push 0
jz disabled
# @input current
push 0
jz stale
# @input engine
push 0
jz check
push "File protection active and update checks current."
print
halt

unavailable:
push "Scanner starting or unavailable. Check the service before opening downloads."
print
halt
inactive:
push "On-access protection is off. Check the file watcher."
print
halt
disabled:
push "Automatic checks are off. Review the update timers."
print
halt
stale:
push "Confirm signature updates on a trusted network."
print
halt
check:
push "Confirm the current LTS engine and its support window."
print
halt
unknown:
push "Unrecognised antivirus request."
print
halt
