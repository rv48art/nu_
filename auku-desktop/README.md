# auku_ 7B Desktop 1.3

auku_ is a desktop assistant for Windows and Linux. It starts locally and lets you choose the model, processor, microphone and speakers. Press **Ctrl+D** to change those settings or review options for a cloud provider or your own server.

**Created with assistance from OpenAI Codex (GPT-6).** The recommended local model for chat is Qwen2.5 7B Instruct, available separately through Ollama.

The nu_ program [auku_7B.nu](auku_7B.nu) selects the local Qwen2.5 7B model, builds system instructions and applies learned preferences. [auku_7B.nus](auku_7B.nus) is its symbol representation. The same [assistant programs](../shared/auku) run across nu_ Home and the desktop. Python and PySide6 connect them to the window system, encrypted storage and Ollama. You can inspect and edit the programs locally. Changing them does not retrain Qwen.

## Build and run

Start in the `auku-desktop` directory of a fresh checkout. Use Python 3.11 or later. The preparation step collects the shared nu_ programs and platform files into a new output directory. It leaves existing output intact.

**Windows PowerShell**

```powershell
python prepare.py windows
Set-Location out/1.3/windows
```

**Linux**

```sh
python3 prepare.py linux
cd out/1.3/linux
```

Continue in the prepared directory. The Windows `Install.ps1` script is for a packaged build with its runtime and `App.json` manifest. Use the Python entry point below when running from source.

- Install PySide6 for your Python interpreter. On Debian 13 use python3-pyside6.qtwidgets, python3-pyside6.qtsvg, qt6-qpa-plugins and libsodium23. GUI tests also use python3-pyside6.qttest.
- Install [Ollama](https://ollama.com/) locally. Choose **+** by the model picker to download Qwen2.5 7B Instruct or to add a model already installed on the same computer. Adding a local model saves its digest for subsequent checks. Downloads use the internet and may take several gigabytes.
- Run `python app.py` on Windows or `python3 app.py` on Linux. For a Debian package use `python3 build_deb.py` inside the prepared Linux folder.
- To regenerate the Ollama definition, run `python generate_7b.py`. With Qwen2.5 7B Instruct already present, `ollama create auku_:7b -f Modelfile.7b` creates the optional command-line profile. Use a new tag if that name is already in use.

## Compute & devices

Click **Compute · Auto** at the top or press **Ctrl+D**. [Compute.nu](Compute.nu) defines the processor choices, local context budgets and the cloud instruction. [Compute.nus](Compute.nus) and [Focus.nus](Focus.nus) provide their symbol forms. The platform adapters implement hardware discovery, inference, speech and TLS.

- **This computer** is the startup mode. Choose Automatic, CPU only, GPU acceleration or an individually detected NVIDIA GPU. Set the CPU thread count, the model's context (2,048, 4,096 or 8,192 tokens) and how long Ollama should retain it. These tune memory use, without enforcing a fixed RAM limit. Large models may split work across CPU and GPU.
- A named GPU uses a separate, local-only Ollama process for the reply, with the selected adapter visible to CUDA. It exits after each turn. The local service, global environment and other programs are left alone. If the device is missing, choose another in Compute. The Linux native 0.6B runtime supports CPU threads and uses its own context.
- **Hardware** reports CPU, thread count, current memory and NVIDIA driver and video memory where available. Refresh for an updated reading. After an explicit device request, inspect the last runtime placement here. If a model is unloaded immediately, a measurement might be unavailable.
- **Voice** lists local microphone and speaker choices. Press the microphone or **Ctrl+Shift+M** once to record and again to transcribe. Recording ends after 30 seconds. **Esc** discards it. Review the draft, then send it yourself. Read a reply aloud with its speaker button. The first 2,400 characters are used. Windows uses installed System.Speech voices and its first offline recognition language. Linux needs PySide6 QtMultimedia, a working audio backend and espeak-ng. Linux dictation also needs Python Vosk and a language model unpacked to `~/.local/share/nu_/speech/vosk`. Text chat works without voice components.

## Cloud services and personal servers

1. Choose **Cloud service** for Ollama Cloud, OpenAI, Gemini, Anthropic, OpenRouter or DeepSeek. For another compatible service, choose **My server**, choose its API format and enter its HTTPS base address. A server using the OpenAI Chat Completions protocol often ends in `/v1`. Ollama accepts an origin with an optional `/api`. An Anthropic Messages server typically uses `/v1`. Use a trusted endpoint with a certificate accepted by this computer.
2. Enter the key in **Session key**. Enter a chat model ID or use **Get models**. Model lists can include services outside this app's text chat support. The Ollama Cloud catalogue is public. Other providers may need your key to list models. A model hosted by the selected provider handles the answer. Switching to cloud does not upload the local Qwen weights.
3. Choose **Apply**. The top bar shows the provider and model. Local commands still run here. When a message requires remote inference, auku_ previews the exact JSON request and destination. The current message, including any text you inserted, and the focus instruction are sent only after **Send once**. Choosing **Keep editing** sends nothing. No saved facts, earlier messages, microphone recordings or device list are included. Usage can incur provider charges. Stopping a reply cannot retract a request already sent.
4. Choose **Use local defaults** and then **Apply** to restore local choices. Reopening the app always starts locally. Keys are held only in the open window, never saved to the chat profile. Saved cloud answers follow the same local learning setting as other chats. Keep service keys out of messages.

## Focus

Use **Auto** beside the paperclip for normal conversation. Choose **Explain**, **Write**, **Code** or **Plan** to guide the current conversation. [Focus.nu](Focus.nu) selects the instructions and learning topic. The last focus is restored when you reopen a saved conversation. A new chat starts in Auto. The **+** beside the model opens Add model.

## Learning

Use “Remember that my project is called Starling” or “Teach: Project number? => 271”. The thumbs under a reply train the four-style preference model in [Learn.nu](../shared/auku/Learn.nu). Open Memory to edit details and reset preferences. Pausing learning starts a temporary chat. Erasing learned information and deleting chat history are independent operations. Avoid entering sensitive credentials.

Windows uses DPAPI for the current account. Linux uses libsodium with a private per-user key. Keep the key and data together when backing up. The profile format is platform-specific. A model receives limited prior context and relevant memories on this computer. The news feature uses public feeds when requested. Chat output cannot execute commands.

## Tests

Run `test_engine.py`, `test_profile_store.py`, `test_focus.py`, `test_model_ui.py`, `test_compute.py` and `test_compute_ui.py` separately in a prepared working copy. Use an isolated test account or temporary configuration path on Linux. The model-picker tests simulate downloads. Provider tests use synthetic requests and replies. They never spend inference credits. The local profile and weights are excluded from the repository.
