# nu_ Files    /    Read a signature in Raw bytes mode.
# The prefix is a clue. This does not validate the rest of the file.
# Compare the first 128-byte record only. Input bytes begin at slot 9.
# @slot event 0
# @slot index 1
# @slot size 4
# @slot width 7
load @event
push 1
eq
jz finish
load @index
push 1
eq
jz done

png:
load @width
push 8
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
push "PNG image"
print
halt

gif87:
load @width
push 6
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
push "GIF image"
print
halt

gif89:
load @width
push 6
ge
jz jpg
load 9
push 71
eq
jz jpg
load 10
push 73
eq
jz jpg
load 11
push 70
eq
jz jpg
load 12
push 56
eq
jz jpg
load 13
push 57
eq
jz jpg
load 14
push 97
eq
jz jpg
push "GIF image"
print
halt

jpg:
load @width
push 3
ge
jz bmp
load 9
push 255
eq
jz bmp
load 10
push 216
eq
jz bmp
load 11
push 255
eq
jz bmp
push "JPEG image"
print
halt

bmp:
load @width
push 2
ge
jz webp
load 9
push 66
eq
jz webp
load 10
push 77
eq
jz webp
push "BMP header"
print
halt

webp:
load @width
push 12
ge
jz wav
load 9
push 82
eq
jz wav
load 10
push 73
eq
jz wav
load 11
push 70
eq
jz wav
load 12
push 70
eq
jz wav
load 17
push 87
eq
jz wav
load 18
push 69
eq
jz wav
load 19
push 66
eq
jz wav
load 20
push 80
eq
jz wav
push "WebP image"
print
halt

wav:
load @width
push 12
ge
jz avi
load 9
push 82
eq
jz avi
load 10
push 73
eq
jz avi
load 11
push 70
eq
jz avi
load 12
push 70
eq
jz avi
load 17
push 87
eq
jz avi
load 18
push 65
eq
jz avi
load 19
push 86
eq
jz avi
load 20
push 69
eq
jz avi
push "WAVE audio"
print
halt

avi:
load @width
push 12
ge
jz ogg
load 9
push 82
eq
jz ogg
load 10
push 73
eq
jz ogg
load 11
push 70
eq
jz ogg
load 12
push 70
eq
jz ogg
load 17
push 65
eq
jz ogg
load 18
push 86
eq
jz ogg
load 19
push 73
eq
jz ogg
load 20
push 32
eq
jz ogg
push "AVI video"
print
halt

ogg:
load @width
push 4
ge
jz flac
load 9
push 79
eq
jz flac
load 10
push 103
eq
jz flac
load 11
push 103
eq
jz flac
load 12
push 83
eq
jz flac
push "Ogg container"
print
halt

flac:
load @width
push 4
ge
jz midi
load 9
push 102
eq
jz midi
load 10
push 76
eq
jz midi
load 11
push 97
eq
jz midi
load 12
push 67
eq
jz midi
push "FLAC audio"
print
halt

midi:
load @width
push 4
ge
jz mp3
load 9
push 77
eq
jz mp3
load 10
push 84
eq
jz mp3
load 11
push 104
eq
jz mp3
load 12
push 100
eq
jz mp3
push "MIDI sequence"
print
halt

mp3:
load @width
push 3
ge
jz iso
load 9
push 73
eq
jz iso
load 10
push 68
eq
jz iso
load 11
push 51
eq
jz iso
push "ID3 metadata"
print
halt

iso:
load @width
push 8
ge
jz matroska
load 13
push 102
eq
jz matroska
load 14
push 116
eq
jz matroska
load 15
push 121
eq
jz matroska
load 16
push 112
eq
jz matroska
push "ISO media family"
print
halt

matroska:
load @width
push 4
ge
jz pdf
load 9
push 26
eq
jz pdf
load 10
push 69
eq
jz pdf
load 11
push 223
eq
jz pdf
load 12
push 163
eq
jz pdf
push "EBML container"
print
halt

pdf:
load @width
push 5
ge
jz rtf
load 9
push 37
eq
jz rtf
load 10
push 80
eq
jz rtf
load 11
push 68
eq
jz rtf
load 12
push 70
eq
jz rtf
load 13
push 45
eq
jz rtf
push "PDF document"
print
halt

rtf:
load @width
push 5
ge
jz epub
load 9
push 123
eq
jz epub
load 10
push 92
eq
jz epub
load 11
push 114
eq
jz epub
load 12
push 116
eq
jz epub
load 13
push 102
eq
jz epub
push "RTF document"
print
halt

epub:
load @width
push 4
ge
jz zip
load 9
push 80
eq
jz zip
load 10
push 75
eq
jz zip
load 11
push 3
eq
jz zip
load 12
push 4
eq
jz zip
push "ZIP family"
print
halt

zip:
load @width
push 4
ge
jz gz
load 9
push 80
eq
jz gz
load 10
push 75
eq
jz gz
load 11
push 5
eq
jz gz
load 12
push 6
eq
jz gz
push "ZIP family"
print
halt

gz:
load @width
push 3
ge
jz seven
load 9
push 31
eq
jz seven
load 10
push 139
eq
jz seven
load 11
push 8
eq
jz seven
push "gzip stream"
print
halt

seven:
load @width
push 6
ge
jz rar
load 9
push 55
eq
jz rar
load 10
push 122
eq
jz rar
load 11
push 188
eq
jz rar
load 12
push 175
eq
jz rar
load 13
push 39
eq
jz rar
load 14
push 28
eq
jz rar
push "7-Zip archive"
print
halt

rar:
load @width
push 6
ge
jz ole
load 9
push 82
eq
jz ole
load 10
push 97
eq
jz ole
load 11
push 114
eq
jz ole
load 12
push 33
eq
jz ole
load 13
push 26
eq
jz ole
load 14
push 7
eq
jz ole
push "RAR archive"
print
halt

ole:
load @width
push 8
ge
jz sqlite
load 9
push 208
eq
jz sqlite
load 10
push 207
eq
jz sqlite
load 11
push 17
eq
jz sqlite
load 12
push 224
eq
jz sqlite
load 13
push 161
eq
jz sqlite
load 14
push 177
eq
jz sqlite
load 15
push 26
eq
jz sqlite
load 16
push 225
eq
jz sqlite
push "OLE document"
print
halt

sqlite:
load @width
push 16
ge
jz blend
load 9
push 83
eq
jz blend
load 10
push 81
eq
jz blend
load 11
push 76
eq
jz blend
load 12
push 105
eq
jz blend
load 13
push 116
eq
jz blend
load 14
push 101
eq
jz blend
load 15
push 32
eq
jz blend
load 16
push 102
eq
jz blend
load 17
push 111
eq
jz blend
load 18
push 114
eq
jz blend
load 19
push 109
eq
jz blend
load 20
push 97
eq
jz blend
load 21
push 116
eq
jz blend
load 22
push 32
eq
jz blend
load 23
push 51
eq
jz blend
load 24
push 0
eq
jz blend
push "SQLite database"
print
halt

blend:
load @width
push 7
ge
jz elf
load 9
push 66
eq
jz elf
load 10
push 76
eq
jz elf
load 11
push 69
eq
jz elf
load 12
push 78
eq
jz elf
load 13
push 68
eq
jz elf
load 14
push 69
eq
jz elf
load 15
push 82
eq
jz elf
push "Blender file"
print
halt

elf:
load @width
push 4
ge
jz pe
load 9
push 127
eq
jz pe
load 10
push 69
eq
jz pe
load 11
push 76
eq
jz pe
load 12
push 70
eq
jz pe
push "ELF program"
print
halt

pe:
load @width
push 2
ge
jz dex
load 9
push 77
eq
jz dex
load 10
push 90
eq
jz dex
push "MZ program header"
print
halt

dex:
load @width
push 4
ge
jz class
load 9
push 100
eq
jz class
load 10
push 101
eq
jz class
load 11
push 120
eq
jz class
load 12
push 10
eq
jz class
push "Android DEX"
print
halt

class:
load @width
push 4
ge
jz wasm
load 9
push 202
eq
jz wasm
load 10
push 254
eq
jz wasm
load 11
push 186
eq
jz wasm
load 12
push 190
eq
jz wasm
push "Java or Mach-O magic"
print
halt

wasm:
load @width
push 4
ge
jz nu
load 9
push 0
eq
jz nu
load 10
push 97
eq
jz nu
load 11
push 115
eq
jz nu
load 12
push 109
eq
jz nu
push "WebAssembly"
print
halt

nu:
load @width
push 8
ge
jz unknown
load 9
push 110
eq
jz unknown
load 10
push 117
eq
jz unknown
load 11
push 95
eq
jz unknown
load 12
push 70
eq
jz unknown
load 13
push 13
eq
jz unknown
load 14
push 10
eq
jz unknown
load 15
push 26
eq
jz unknown
load 16
push 1
eq
jz unknown
push "nu_ file"
print
halt

unknown:
push "Unrecognised prefix"
print
halt

finish:
load @event
push 2
eq
jz done
load @size
jz empty
halt
empty:
push "Empty file"
print
done:
halt
