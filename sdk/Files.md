# nu_ Files, program inputs and engine source

## Open a file

Use nu_ Files on Windows, Linux or Android. Choose a picture, recording, movie, archive, source file, program, book or document. On Windows and Linux you can also drop a file on the reader. Android accepts one file from the system Share menu.

Text and source are read as data. PDF has page controls. Office Open XML, OpenDocument and EPUB offer excerpts. Inspect ZIP member names and sizes without unpacking a directory. For unfamiliar binary data the viewer displays offsets, hexadecimal bytes and readable characters. Supported media codecs depend on the platform. Preview support and lossless storage are separate capabilities.

Choose **Save a nu_ copy** to keep the original bytes with a title, original extension and checksums. Choose **Export original** to restore those bytes. Select a different available format for a real media conversion. Encoding into JPEG or a lossy sound or video format can reduce quality. Keep the original. The reader needs free space for its working copy and export.

| File | Purpose | Examples of input |
| --- | --- | --- |
| `.nuimg` | Picture | PNG, JPEG, WebP |
| `.nuaud` | Audio | WAV, MP3, FLAC |
| `.nuvid` | Video | MP4, MOV, WebM |
| `.nuapp` | Program, code or package | nu_, NUB, HTML, EXE, APK |
| `.nufile` | Document, project or other data | PDF, JSON, ZIP, text, binary |

The supported extension list lives in [types.tsv](Files/types.tsv). Unsupported input can be preserved as generic binary data and restored as `.bin`. Titles are sanitized for portability. Exact restoration refers to file contents. The timestamp, original path, permissions, extended attributes and exact punctuation of a file name are outside the format.

An EXE still targets Windows. An APK still targets Android. Restoring a package does not run or install it. Confirm the export of program data explicitly and verify its publisher separately before use. To target several platforms from one project, use the same nu_ rules with their host engines or export a self-contained HTML app from Create. Use the platform compiler to produce platform-specific binaries. Native apps may need their original signing key to update an existing installation. Keep keys private.

## Build for Windows or Android

Open a trusted nu_ VM program in the desktop reader. Choose **Build .exe** on Windows to create an unsigned, standalone x64 program. Choose **Test APK** on a desktop with Android SDK 35, Build Tools 35.0.1 and JDK 17 installed to make a local Android test app. Configure ANDROID_HOME and JAVA_HOME first. The desktop builder accepts source, .nub bytecode and .nuapp containing either one. These targets run a single program and present its printed output. Programs which need a host event loop, graphics engine, files or system actions use their respective host adapter.

The CLI supports input values and repeatable signing. For example, from a Windows language kit, use separate output names.

    nu_.cmd file encode sdk/examples/Square.nu Square.nuapp
    nu_.cmd app Square.nuapp Square.exe
    nu_.cmd app Square.nuapp Square.apk --id local.example.square --test-key

On an Android device, use your normal installation process for a trusted APK. Its first run displays 144. The Windows application presents the same number. To capture a console result from a Windows build, run the EXE with --stdout and redirect its output. Any text supplied with --read or --arg is embedded in the resulting program. Never bind a password or other private value into an app you will share.

The temporary APK testing key is discarded. An APK signed with a fresh key cannot update that installation. For your own releases, use --keystore with a local PKCS12 file and --alias with your key alias, in place of --test-key. Choose your own stable application ID. Increase --version-code for each update. Enter the key password only at the local interactive prompt. This builder uses the same password for key and store. Keep the key and its backup separate from your project. The Android app uses API 28 or newer and requests no permissions. The Windows app needs the matching x64 Windows APIs. Building an EXE requires Windows. External apps, store publishing, certificates and engine projects have their own build processes.

## Command line

From the full source or standalone language kit on Windows use `nu_.cmd`. In Linux nu_ OS use `nu_`. In an extracted portable source tree use `python3 -IB tools/nu.py`. Use a fresh destination name.

    nu_.cmd file encode image.png image.nuimg
    nu_.cmd file verify image.nuimg
    nu_.cmd file decode image.nuimg restored.png
    nu_.cmd file encode unusual.xyz backup.nufile --binary
    nu_.cmd file encode sdk/examples/Score.nu Score.nuapp
    nu_.cmd file decode Score.nuapp score-copy.nu --allow-program
    nu_.cmd build score-copy.nu Score.nub

On Linux the OS launcher also accepts `nu_ files [file]` to open the graphical reader.

## Read one file from a nu_ program

In nu_ Files, open the data file and select **Read with nu_**. Try **File details**, **Text lines** or **Raw bytes** with the built-in Read.nu example. **Choose program** lets you select your own trusted reader. Android accepts .nu text or .nuapp containing .nu text and checks with you before running it. The desktop also accepts .nub. In Studio, open **Library → Read.nu**, then use **Read file** above Output to select file details, text lines or bytes. You can perform the same operation from the terminal.

    nu_.cmd read sdk/examples/Read.nu image.nuimg
    nu_.cmd read sdk/examples/Read.nu notes.txt --mode lines
    nu_.cmd read sdk/examples/Read.nu data.bin --mode bytes

The caller selects a local regular file. The program has no path-opening command. The reader verifies both checksums of a wrapped file before the first event. The program receives the original bytes or metadata. Ordinary files use the same interface. Each event starts with a fresh operand stack. Put persistent values in slots 512 and higher. Outputs are printed as JSON arrays. Only run programs you trust.

| Slot | Value |
| --- | --- |
| 0 | Event. 0 starts the file, 1 delivers one record and 2 ends the file. |
| 1 | Record index starting at 1. The end event gives the total number of records. |
| 2 | Family 1 to 5 in the order of the file table above. |
| 3 | Original extension, or bin for unknown formats. |
| 4 | Original byte count. |
| 5 | Lowercase SHA-256 of the original bytes. |
| 6 | Suggested output name, without a path. |
| 7 | Number of bytes in the current record. |
| 8 | Current UTF-8 line, without the line separator, or the empty string. |
| 9…136 | Up to 128 byte values for binary records. Use slot 7 to ignore padding. |

The default info mode computes metadata for up to 8 GiB. Lines mode accepts up to 64 MiB of UTF-8, ignores an initial UTF-8 BOM, recognizes CR, LF and CRLF, and limits each line to 4096 UTF-8 bytes without NUL. Bytes mode accepts up to 8 MiB. Both streaming modes use a temporary snapshot and accept up to 100,000 records. The Android app works on its already verified private copy. It limits custom source to 64 KiB, text to 4 MiB, bytes to 1 MiB, records to 8,192 and displayed output to 65,536 characters. It checks a 15-second deadline between events. Desktop Files checks that the original file digest is unchanged and limits output to 128 KiB within 90 seconds. The CLI limits printed results to 8 MiB. A failed operation may have printed earlier events. Studio displays up to 128 KiB and stops the helper after 90 seconds.

For a short message, declare a named string input and use `--read message=note.txt` with run, events, build, read or check. This binds at most 4096 UTF-8 bytes as a string. Quotes and line breaks stay data. **Build embeds bound values in its output**. Keep personal notes and credentials out of build inputs.

    # @input message
    push ""
    print
    halt

## Engine units and resources

A plain nu_ program runs on the VM. An engine unit compiles to editable host source. Its first line identifies the target. An asset compiles to resource bytes. The SDK can check or build either format without running its output.

    nu_.cmd check sdk/examples/Bonus.nu
    nu_.cmd build sdk/examples/Bonus.nu bonus.js

The editable example contains the following rule.

    # @unit 1 javascript
    @bonus @base @items define:2
        @base @items add 3 mul return-value
    end

This emits a JavaScript function that returns `(base + items) * 3`. Change the multiplier to edit the game rule. For a Python or Godot function, change the target to `python` or `godot` and omit the final `end`. The compiler infers grouping for handwritten postfix expressions. Imported units may contain the `exact` option, layout hints and literal text tokens to preserve original precedence, literals, comments and engine-specific constructs. Use explicit `par` when changing grouping in exact mode. A parser warning means the importer preserved syntax beyond the grammar it recognized. Always build with the target engine and test intended changes.

An example of a small scene resource follows.

    # @asset 1 scene
    section "application"
    set title "\"My project\""
    blank

Resource instructions include typed PNG chunks, RIFF blocks, model sections, scene settings, text lines and byte pages. Some binary assets are opaque data even in resource form. Identical originals share a resource in the collection. Editing a shared resource affects every reference when building with the edited flag. Work in a private copy.

## Rebuild an editable project

Read the project name from the collection's projects folder. The destination must be a new directory under a folder you own. Run verification alone by omitting the destination. Use the fallback host tools after reviewing any generated source. Existing projects stay in place.

    nu_.cmd project Collection all
    nu_.cmd project Collection yolk-volt MyYolk
    nu_.cmd project Collection yolk-volt MyYolkEdited --edited

Review the reported number of changed files. The engine is still required. Use `tools/nu_os_project.py` from the supplied source checkout to rebuild the nu_ OS project with its supporting repository metadata. The system projects do not grant rights to publish games, licensed data, voices or third-party assets.

## Container v1 for implementers

All integers are unsigned big-endian. The fixed prefix is 24 bytes.

| Offset | Width | Field |
| --- | --- | --- |
| 0 | 8 | Hex 6e 75 5f 46 0d 0a 1a 01 |
| 8 | 1 | Family number |
| 9 | 1 | Flags, zero |
| 10 | 1 | Extension length 1…16 |
| 11 | 1 | Reserved, zero |
| 12 | 2 | Title length 1…200 |
| 14 | 2 | Chunk size exponent 18 |
| 16 | 8 | Original size up to 8 GiB |

Append the lowercase ASCII extension without a dot and the NFC UTF-8 title. The extension must match the family and the title must pass `safe_title` in [nu_file.py](nu_file.py). Until the stated size is reached, read a one-byte mode and a four-byte stored length followed by one data block. Mode 0 stores the exact expected chunk. Mode 1 stores a single zlib stream strictly smaller than its uncompressed chunk. The expected output is the smaller of 262144 bytes and the remaining original size. Reject unexpected extra data and size mismatches.

Append the 32-byte SHA-256 of the original, then the 32-byte SHA-256 of everything from the header through that first digest. End the file there. These checks detect damage. Anyone with write access can replace the content and its checksums. The format does not provide confidentiality or publisher authentication.
