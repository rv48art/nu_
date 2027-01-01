# Media.nu in Raw bytes mode. Examine a few common headers without opening a codec.
# Values are claims in the first block. This does not validate or play media.
# @slot event 0
# @slot record 1
# @slot width 7
load @event
jz start
load @event
push 2
eq
jz block
load @record
jz empty
halt
start:
halt
block:
load @record
push 1
eq
jz stop

png:
load @width
push 33
ge
jz gif87
load 9
push 137
eq
jz gif87
load 10
push 80
eq
jz gif87
load 11
push 78
eq
jz gif87
load 12
push 71
eq
jz gif87
load 13
push 13
eq
jz gif87
load 14
push 10
eq
jz gif87
load 15
push 26
eq
jz gif87
load 16
push 10
eq
jz gif87
load 17
push 0
eq
jz gif87
load 18
push 0
eq
jz gif87
load 19
push 0
eq
jz gif87
load 20
push 13
eq
jz gif87
load 21
push 73
eq
jz gif87
load 22
push 72
eq
jz gif87
load 23
push 68
eq
jz gif87
load 24
push 82
eq
jz gif87
push "PNG header"
print
push "Width in pixels"
print
load 25
push 256
mul
load 26
add
push 256
mul
load 27
add
push 256
mul
load 28
add
print
push "Height in pixels"
print
load 29
push 256
mul
load 30
add
push 256
mul
load 31
add
push 256
mul
load 32
add
print
push "Bit depth"
print
load 33
print
halt

gif87:
load @width
push 13
ge
jz gif89
load 9
push 71
eq
jz gif89
load 10
push 73
eq
jz gif89
load 11
push 70
eq
jz gif89
load 12
push 56
eq
jz gif89
load 13
push 55
eq
jz gif89
load 14
push 97
eq
jz gif89
jump gif

gif89:
load @width
push 13
ge
jz wave
load 9
push 71
eq
jz wave
load 10
push 73
eq
jz wave
load 11
push 70
eq
jz wave
load 12
push 56
eq
jz wave
load 13
push 57
eq
jz wave
load 14
push 97
eq
jz wave
gif:
push "GIF header"
print
push "Canvas width"
print
load 16
push 256
mul
load 15
add
print
push "Canvas height"
print
load 18
push 256
mul
load 17
add
print
halt

wave:
load @width
push 44
ge
jz other
load 9
push 82
eq
jz other
load 10
push 73
eq
jz other
load 11
push 70
eq
jz other
load 12
push 70
eq
jz other
load 17
push 87
eq
jz other
load 18
push 65
eq
jz other
load 19
push 86
eq
jz other
load 20
push 69
eq
jz other
load 21
push 102
eq
jz other
load 22
push 109
eq
jz other
load 23
push 116
eq
jz other
load 24
push 32
eq
jz other
load 25
push 16
eq
jz other
load 26
push 0
eq
jz other
load 27
push 0
eq
jz other
load 28
push 0
eq
jz other
load 29
push 1
eq
jz other
load 30
push 0
eq
jz other
load 45
push 100
eq
jz other
load 46
push 97
eq
jz other
load 47
push 116
eq
jz other
load 48
push 97
eq
jz other
push "PCM WAV header"
print
push "Channels"
print
load 32
push 256
mul
load 31
add
print
push "Sample rate in Hz"
print
load 36
push 256
mul
load 35
add
push 256
mul
load 34
add
push 256
mul
load 33
add
print
push "Bits per sample"
print
load 44
push 256
mul
load 43
add
print
push "Audio data bytes"
print
load 52
push 256
mul
load 51
add
push 256
mul
load 50
add
push 256
mul
load 49
add
print
halt
empty:
push "Empty file"
print
halt
other:
push "Expected PNG, GIF or a standard PCM WAV header"
print
stop:
halt
