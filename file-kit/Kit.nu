# SPDX-License-Identifier: GPL-3.0-or-later
# First part of each row is the path in the full nu_ OS release.
# Second part is the path under the extracted kit. The adapter verifies inputs.
# @input desktop
push 1
jz mobile
push "nu_ Files/Windows/Install nu_ Files 0.1.1.exe|Windows/Install nu_ Files 0.1.1.exe"
print
push "nu_ Files/Build reader apps/Install nu_ File Apps 0.1.0.exe|Windows/Install nu_ File Apps 0.1.0.exe"
print
push "nu_ Files/Examples/Read a file/Words.exe|Windows/Words.exe"
print
push "source/files/Components.txt|Licences/Windows reader.txt"
print
push "source/reader-apps/windows/Components.txt|Licences/Windows builder.txt"
print
push "Windows/notices/LGPLv2.1.txt|Licences/LGPLv2.1.txt"
print
push "Windows/notices/LGPLv3.txt|Licences/LGPLv3.txt"
print

mobile:
push "nu_ Files/Android/nu_Files_0.1.1.apk|Android/nu_Files_0.1.1.apk"
print
push "nu_ Files/Examples/Read a file/Words.apk|Android/Words.apk"
print
push "source/LICENSE|Licences/GPL-3.0.txt"
print
push "source/FREEWARE.md|Licences/Freeware.txt"
print
push "source/sdk/fonts/OFL.txt|Licences/NuMono-OFL.txt"
print
push "source/sdk/fonts/NuMono-Regular.ttf|Guide/NuMono-Regular.ttf"
print
push "source/sdk/Files/types.tsv|Guide/Extensions.tsv"
print
push "Watch/nu_Reader_Studio.mp4|Guide/Reader Studio.mp4"
print
push "nu_ Files/Reader Studio.html|Browser/Reader Studio.html"
print
push "nu_ Files/Quick Read.html|Browser/Quick Read.html"
print
push "nu_ Files/Compare.html|Browser/Compare.html"
print
push "nu_ Files/Examples/Read a file/Letter.txt|Samples/Letter.txt"
print
push "nu_ Files/Examples/Read a file/Letter.nufile|Samples/Letter.nufile"
print
push "nu_ Files/Examples/Read a file/Colours.txt|Samples/Colours.txt"
print
push "nu_ Files/Examples/Read a file/Colours.nufile|Samples/Colours.nufile"
print
push "nu_ Files/Examples/Read a file/Studio.csv|Samples/Studio.csv"
print
push "nu_ Files/Examples/Read a file/Studio.nufile|Samples/Studio.nufile"
print
push "nu_ Files/Examples/Read a file/Yolk63.png|Samples/Yolk63.png"
print
push "nu_ Files/Examples/Read a file/Yolk63.nuimg|Samples/Yolk63.nuimg"
print
push "nu_ Files/Examples/Read a file/Android-Colours.nufile|Samples/Android-Colours.nufile"
print
push "nu_ Files/Examples/Read a file/Words.nu|Readers/Words.nu"
print
push "nu_ Files/Examples/Read a file/Words.nuapp|Readers/Words.nuapp"
print
push "nu_ Files/Examples/Read a file/Count.nu|Readers/Count.nu"
print
push "nu_ Files/Examples/Read a file/Count.nuapp|Readers/Count.nuapp"
print
push "nu_ Files/Examples/Read a file/Bytes.nu|Readers/Bytes.nu"
print
push "nu_ Files/Examples/Read a file/Compare.nu|Readers/Compare.nu"
print
push "nu_ Files/Examples/Read a file/Details.nu|Readers/Details.nu"
print
push "nu_ Files/Examples/Read a file/Header.nu|Readers/Header.nu"
print
push "nu_ Files/Examples/Read a file/Media.nu|Readers/Media.nu"
print
push "nu_ Files/Examples/Read a file/Palette.nu|Readers/Palette.nu"
print
push "nu_ Files/Examples/Read a file/Read.nu|Readers/Read.nu"
print
push "nu_ Files/Examples/Read a file/Table.nu|Readers/Table.nu"
print
halt
