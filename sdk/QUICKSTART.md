# Linux developer quickstart
Install Python 3, GCC, make, CMake, OpenSSL and zlib development headers (Debian: python3 python3-venv build-essential cmake libssl-dev zlib1g-dev).

From the extracted SDK:
```
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
make
python -m unittest discover -p 'test*.py'
./native symbols.hdd
cmake -S . -B build
cmake --build build
cmake --install build --prefix "$HOME/.local"
```
The bundled symbol example should print 42. The installed native executable is ~/.local/bin/harudots-native. Python tools remain in the SDK directory. See CORE_STANDARD.md and FORMAT.md. README.md contains historical notes; older limitations may have been superseded. Do not execute untrusted programs or rely on this developer edition for critical secrets.
