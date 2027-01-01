# nu_

**nu_ is a programming language you can write with words or symbols.** The same instructions run in the command-line tools, the nu_ OS desktop and parts of the Android interface. [auku_ 7B Desktop](auku-desktop) uses nu_ programs to choose a model, guide a conversation and apply the preferences you teach it.

**Public source preview** · nu_ OS 2.1 RC4 · auku_ 7B Desktop 1.3 · [GPL-3.0-or-later](LICENSE)

[Try the language](#try-the-language) · [Run auku_](auku-desktop#build-and-run) · [Explore the platforms](#nu_-os) · [Build and test](BUILD.md)

## auku_ 7B Desktop 1.3

auku_ starts on your computer. Use it to explain a program, draft a document or turn an idea into a plan. Choose **Explain**, **Write**, **Code** or **Plan** to guide a conversation. Use **+** beside the model name to add an installed model or download the suggested **Qwen2.5 7B Instruct** through [Ollama](https://ollama.com/).

![auku_ Desktop on Windows showing a new chat, model picker, memory controls and Compute menu](docs/auku-1.3/home.png)

### What changed in 1.3

Press **Ctrl+D** to open **Compute & devices** on Windows or Linux.

| Control | What you can do |
| --- | --- |
| **This computer** | Choose automatic placement, CPU only, GPU acceleration or a detected NVIDIA device. Set the thread count, context length and how long the model stays loaded. |
| **Hardware** | Check available memory, CPU and GPU details, and where the runtime placed the last model when that information is available. |
| **Voice** | Select a microphone and speakers. Press **Ctrl+Shift+M** to dictate an editable draft. Listen to a reply with its speaker button. |
| **Cloud service** | Choose Ollama Cloud, OpenAI, Gemini, Anthropic, OpenRouter or DeepSeek. Review the destination and request before sending. |
| **My server** | Connect to a compatible HTTPS endpoint using the Ollama, OpenAI Chat Completions or Anthropic Messages format. |

<details>
<summary>See the device controls and a sample cloud request</summary>

| Local settings on Linux | Review before sending on Windows |
| --- | --- |
| ![Processor, thread count, context and retention settings](docs/auku-1.3/compute.png) | ![A sample request with the model, destination, prompt and Send once button](docs/auku-1.3/review.png) |

</details>

**Memory is editable.** Ask auku_ to remember a project name, rate a reply to teach it your preferred style, or open **Memory** to review and remove saved facts. Pause learning for a temporary chat. These preferences shape prompts without retraining the model.

**Remote chat is optional.** Choose **Send once** to send the current prompt and focus instructions to the displayed provider. This includes text you paste or dictate. The app leaves out saved memories, earlier messages, raw recordings and device details. Provider keys stay in the open session. Fetching a model list can contact the provider and use your key. Provider charges may apply.

[Set up the desktop app](auku-desktop/README.md) or inspect [model selection](auku-desktop/auku_7B.nu), [focus modes](auku-desktop/Focus.nu), [compute settings](auku-desktop/Compute.nu) and [learning rules](shared/auku/Learn.nu). Python and PySide6 connect these programs to the operating system, storage and model runtimes.

## Try the language

From the repository root, run the reference interpreter with Python 3.11 or later. These examples use the standard library. On systems where Python is called `python3`, use that command instead.

```sh
python tools/nu.py run sdk/examples/Square.nu --arg side=7
python tools/nu.py run studio/Programs/Signal.nu
```

[Square](sdk/examples/Square.nu) prints `49`. [Signal](studio/Programs/Signal.nu) prints `49.0` and then `8.0`, the mean of three samples.

To write a program, save the following as `sum.nu` and run `python tools/nu.py run sum.nu`. The two `push` instructions put numbers on the stack. `add` replaces them with their sum, and `print` displays `19`.

```text
push 12
push 7
add
print
halt
```

| File | Purpose |
| --- | --- |
| [`.nu`](auku-desktop/Compute.nu) | Source with named instructions |
| [`.nus`](auku-desktop/Compute.nus) | The same instructions written with symbols |
| `.nub` | A packed program for the nu_ runtime |

Open [the symbol library](sdk/Symbols.html) locally in a browser. Install [nu_ Mono](sdk/fonts/NuMono-Regular.ttf) to display the instruction glyphs in your editor. The [build guide](BUILD.md#convert-and-build-a-program) shows how to convert between the two notations, build a packed program and run it.

## nu_ OS

nu_ OS brings the language, tools and assistant into a black-and-white interface with round-tipped nu_ Mono lettering and full-colour app icons. Each platform uses its own system services.

| Platform | What this repository includes |
| --- | --- |
| [Android](android-system) | [nu_ Home](mobile), emulator integration and an [ARM64 phone target](phone). Physical phones require compatible vendor files, signing and device testing. |
| [Linux](build) | A [Debian desktop](studio), [system overlay](overlay) and installer build recipes. |
| [Windows](desktop/windows) | A desktop workspace and [launcher](launcher) running as Windows applications. |
| [Raspberry Pi](pi-system) | 64-bit desktop and [board integration](production/pi) for Pi 4 and Pi 5. Image assembly requires compatible kernel and boot files. |
| [nu_ Portal](portal) | An Android host, a virtual machine and build recipes for a separate Linux guest. |

### Applications and tools

- **[nu_ Create](studio/Create)** combines a drawing workspace, code editor and project tools. The [Android version](create/android) has its own build.
- **[nu_ Files](sdk/Files.md)** previews media, documents and programs. Save a nu_ copy with checksums, export the original bytes or convert supported media.
- **[Oidar](oidar)** plays audio and video and lets you add radio, podcast and TV links.
- **[nu_ Guard](guard)** includes Android scanning and update logic. [Linux integration](overlay/usr/lib/nu-os/guard) connects to separately installed security components.

## Source, licence and development

nu_, nu_ OS and the first-party apps are [free to use](FREEWARE.md) without a purchase, subscription or activation fee. The original source is available under [GPL-3.0-or-later](LICENSE). Fonts and third-party components keep their [own terms](NOTICE.md).

This repository publishes source code. Complete OS images, private apps and game assets, model weights, user profiles, credentials and signing keys are excluded. Read the [platform requirements](BUILD.md) before building. The Android source preview is not ready to flash onto a phone.

**Development credit** · The nu_ project and auku_ Desktop 1.3 were created with assistance from OpenAI Codex (GPT-6). The desktop assistant runs the model you select. Its recommended local model is Qwen2.5 7B Instruct.

Use synthetic data in tests and report security issues privately to the maintainer. Keep personal files, credentials and device identifiers out of public issues.
