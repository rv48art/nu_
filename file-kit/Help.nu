# SPDX-License-Identifier: GPL-3.0-or-later
# Also included as plain text in each archive for native file managers.
push "nu_ Files 0.1.1"
print
push "Extract the whole folder first. Check the ZIP digest against the delivery report."
print
push "Keep the original file. Open only programs you trust."
print
push ""
print
# @input desktop
push 1
jz mobile
push "Windows x64"
print
push "Open Windows and run Install nu_ Files 0.1.1.exe under your own account."
print
push "Install nu_ File Apps 0.1.0.exe only if you want to build your own file readers."
print
push "Words.exe is a standalone word counter. Choose a text file when it opens."
print
push "The supplied Windows programs have no Authenticode signature."
print
push ""
print
mobile:
push "Android"
print
push "Open Android and select nu_Files_0.1.1.apk. Follow the normal Android prompts."
print
push "Words.apk is an optional sample reader. It uses a separate test signature."
print
push "If the signature differs from your installed copy, keep that copy and your data."
print
push ""
print
push "Try a text file"
print
push "1. Open Samples/Letter.txt in nu_ Files. Choose Read with nu_."
print
push "2. Choose a program and open Readers/Words.nuapp. Review its source."
print
push "3. Choose Text lines and run. Expect 23 words, 2 paragraphs and 5 lines."
print
push "4. Repeat with Samples/Letter.nufile. The totals should match."
print
push "You can also open either one in the standalone Words app."
print
push ""
print
push "Save a nu_ copy preserves the original contents. Export original restores them."
print
push "Use the available conversion formats to change a picture, sound or video."
print
push "Use Text lines for Table.nu and Studio.csv. Use Raw bytes for Media.nu and Yolk63.png."
print
push "The reader treats a selected program as data unless you choose to run trusted code."
print
push ""
print
push "The Browser folder contains three independent pages for a recent desktop browser."
print
push "Quick Read inspects a file, Compare checks two inputs and Reader Studio edits programs."
print
push "Open Start here.html for links and limits. Guide/Reader Studio.mp4 is an offline demo."
print
push "The personal edition is freeware. Keep the licences and review rights before sharing."
print
halt
