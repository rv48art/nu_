# Reader builder. A mode and a target determine what a user sees.
# @slot mode 0
# @slot target 1
# Each branch returns the export mode, a title, its explanation,
# the input ceiling and the name of a sample program.
load @mode
jz info
load @mode
push 1
eq
jz bytes
push "lines"
print
push "Text lines"
print
push "Read UTF-8 text one line at a time. Count colours in a list or process a log."
print
push "4 MiB"
print
push "Count"
print
jump target
info:
push "info"
print
push "File details"
print
push "Read the name, original format, size and SHA-256 checksum of a file."
print
push "64 MiB"
print
push "Details"
print
jump target
bytes:
push "bytes"
print
push "Raw bytes"
print
push "Read up to 128 bytes at a time. Inspect any file, even one with an unknown extension."
print
push "1 MiB"
print
push "Bytes"
print
target:
load @target
jz windows
push ".apk"
print
push "Android"
print
push "Build test APK"
print
push "For testing only. Each build uses a new temporary key. Use the command line to sign updates."
print
halt
windows:
push ".exe"
print
push "Windows x64"
print
push "Build EXE"
print
push "The standalone app lets you choose a file or drop it onto the window. No installation required."
print
halt
