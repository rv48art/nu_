# nu_

**nu_ is a programming language with text and symbol notation. nu_ OS brings its tools, desktop and apps to Linux, Windows and Android.** The language, systems and first-party applications are freeware. The original source in this release is available under [GPL-3.0-or-later](LICENSE).

This is a source preview of the 2.1 RC4 work and auku_ Desktop 1.2. The repository includes the language runtime, examples, Android Home code, OS integration and desktop assistant. The Android phone target still needs device-specific work before it can be installed as firmware.

## Run a first program

Use Python 3.11 or later from the repository root. The reference interpreter runs locally.

```sh
python tools/nu.py run studio/Programs/Signal.nu
```

The example prints 49 and 8. To try your own, save this as `sum.nu` and run `python tools/nu.py run sum.nu`.

```text
push 12
push 7
add
print
halt
```

The result is 19. The [SDK](sdk) supports named instructions in `.nu`, their symbol form in `.nus` and packed programs in `.nub`. Explore the [symbol reference](sdk/symbols) and [Studio programs](studio/Programs).

## Find your platform

| Project | Source | Status |
| --- | --- | --- |
| nu_ language | [SDK](sdk) and [CLI](tools/nu.py) | Reference interpreter, compiler, symbols and tests |
| nu_ OS for Android | [Home](mobile), [system](android-system) and [phone target](phone) | Android interface and emulator integration. A physical phone needs its own vendor support, signing and testing. |
| nu_ OS for Linux | [Desktop](studio), [image build](build) and [system overlay](overlay) | Debian desktop and installer integration |
| Windows | [Desktop host](desktop) | Runs as a Windows application |
| Raspberry Pi | [Pi sources](pi-system) | 64-bit Pi 4 and Pi 5 targets |
| auku_ 7B | [Assistant](auku-desktop) and [nu_ source](auku-desktop/auku_7B.nu) | Local desktop chat, model picker, feedback and editable memory |

## auku_ 7B

auku_ uses nu_ programs for routing, examples, personalization and response style. The 7B edition uses Qwen2.5 7B Instruct through local Ollama. With the base model installed, create the terminal profile from the repository root. Choose another tag if you already use this name.

```sh
ollama create auku_:7b -f auku-desktop/Modelfile.7b
ollama run auku_:7b
```

The [desktop app](auku-desktop) adds persistent learning, private chat history, code examples and a model picker. Use **+** beside the model name to select an installed model or download a suggested one. Model weights are obtained separately.

## Release boundaries

See [build notes](BUILD.md), [component terms](NOTICE.md) and [freeware policy](FREEWARE.md). This source release excludes signing material, private games and media, third-party packages, user profiles, complete OS images and device backups. Some packaging and hardware targets need separate dependencies. The source preview does not certify security or authorize flashing a phone.

Use synthetic data in tests. Report security issues privately to the maintainer and leave credentials, device IDs and personal files out of issues.
