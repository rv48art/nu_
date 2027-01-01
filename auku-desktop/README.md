# auku_ 7B desktop

The nu_ program [auku_7B.nu](auku_7B.nu) selects the local Qwen2.5 7B model, builds system instructions and applies learned preferences. [auku_7B.nus](auku_7B.nus) is its symbol representation. The same [assistant programs](../shared/auku) run across nu_ Home and the desktop. Python and PySide6 connect them to the window system, encrypted storage and Ollama. You can inspect and edit the programs locally. Changing them does not retrain Qwen.

## Build and run

From this directory use `python prepare.py windows` or `python3 prepare.py linux` with Python 3.11 or later. This assembles a standalone source folder in `out/windows` or `out/linux`. Work inside that folder for the next steps.

- Install PySide6 for your Python interpreter. On Debian 13 use python3-pyside6.qtwidgets, python3-pyside6.qtsvg, qt6-qpa-plugins and libsodium23. GUI tests also use python3-pyside6.qttest.
- Install [Ollama](https://ollama.com/) locally. Choose **+** by the model picker to download Qwen2.5 7B Instruct or to add a model already installed on the same computer. Adding a local model saves its digest for subsequent checks. Downloads use the internet and may take several gigabytes.
- Run `python app.py` on Windows or `python3 app.py` on Linux. For a Debian package use `python3 build_deb.py` inside the prepared Linux folder.
- To regenerate the Ollama definition, run `python generate_7b.py`. With Qwen2.5 7B Instruct already present, `ollama create auku_:7b -f Modelfile.7b` creates the optional command-line profile. Use a new tag if that name is already in use.

## Focus

Use **Auto** beside the paperclip for normal conversation. Choose **Explain**, **Write**, **Code** or **Plan** to guide the current conversation. [Focus.nu](Focus.nu) selects the instructions and learning topic. The last focus is restored when you reopen a saved conversation. A new chat starts in Auto. The **+** beside the model opens Add model.

## Learning

Use “Remember that my project is called Starling” or “Teach: Project number? => 271”. The thumbs under a reply train the four-style preference model in [Learn.nu](../shared/auku/Learn.nu). Open Memory to edit details and reset preferences. Pausing learning starts a temporary chat. Erasing learned information and deleting chat history are independent operations. Avoid entering sensitive credentials.

Windows uses DPAPI for the current account. Linux uses libsodium with a private per-user key. Keep the key and data together when backing up. The profile format is platform-specific. A model receives limited prior context and relevant memories on this computer. The news feature uses public feeds when requested. Chat output cannot execute commands.

## Tests

Run `test_engine.py`, `test_profile_store.py` and `test_model_ui.py` separately in a prepared working copy. Use an isolated test account or temporary configuration path on Linux. The model-picker tests simulate downloads. The local profile and weights are excluded from the repository.
