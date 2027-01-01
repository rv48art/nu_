# Building nu_ from source

The fastest way to try nu_ is to run the reference interpreter. Start in the repository root with Python 3.11 or newer. The first six commands use only the standard library. Use `python3` on systems where that is the Python 3 executable.

```sh
python -ISB -X utf8 tools/nu.py --version
python -ISB -X utf8 tools/nu.py test
python -ISB -X utf8 tools/nu.py run sdk/examples/Square.nu --arg side=7
python -ISB -X utf8 tools/nu.py run studio/Programs/Signal.nu
python -ISB -X utf8 tools/nu.py system
python -ISB -X utf8 shared/tools/test_rules.py
```

The square prints `49`. Signal prints `49` then `8`. The built-in tests cover 84 spellings, five Studio programs and 13 OS programs. The shared policy suite checks 1,472 decisions in both text and symbols. Use the reference interpreter only with trusted source.

## Convert and build a program

Choose fresh output paths. The commands below write to an empty scratch directory so the original project stays unchanged.

```sh
mkdir scratch
python -ISB -X utf8 tools/nu.py glyphs sdk/examples/Square.nu scratch/Square.nus
python -ISB -X utf8 tools/nu.py names scratch/Square.nus scratch/Readable.nu
python -ISB -X utf8 tools/nu.py build scratch/Readable.nu scratch/Square.nub --arg side=7
python -ISB -X utf8 tools/nu.py run scratch/Square.nub
```

Open [the symbol library](sdk/Symbols.html) in a browser. Install [nu_ Mono](sdk/fonts/NuMono-Regular.ttf) to display the private-use instruction characters in an editor. The font licence is in [OFL.txt](sdk/fonts/OFL.txt). The [typography specimen](typography/Specimen.html) demonstrates the round and monospaced families. Font build scripts use external tools and upstream sources. See [typography](typography/README.md).

The optional native interpreter uses a C11 compiler and the development libraries for zlib and OpenSSL. On Linux, run `make -C sdk native` before using `--native` or running tests that compare native and reference execution. On Windows the SDK expects a separately built `sdk/native.exe`. The full SDK includes historical experiments with additional dependencies and hardware requirements. The standard library smoke tests above are independent of them.

## Test the Android implementation on a computer

Use a JDK with Java 8 source compatibility. Set `JAVA_HOME` to its root and put its bin directory on PATH. The following example uses a POSIX shell and the empty scratch directory from the previous section. The Python command needs an existing writable directory.

```sh
python -ISB -X utf8 shared/tools/test_rules.py --jdk "$JAVA_HOME" --work scratch
mkdir scratch/classes
javac --release 8 -proc:none -encoding UTF-8 -d scratch/classes mobile/src/art/nu/home/Nu.java mobile/src/art/nu/home/Machine.java mobile/src/art/nu/home/Learn.java mobile/tests/NuTest.java
java -cp scratch/classes art.nu.home.NuTest mobile
```

For PowerShell the JDK argument is `--jdk "$env:JAVA_HOME"`. The policy test compiles the Java VM into a temporary directory, compares it with the desktop VM and cleans up. NuTest checks the Android compiler, bytecode, input errors and classifier using [the checked-in examples](mobile/tests/reference.tsv). These tests can run offline without an Android device.

## Android Home and the operating system

Read the two product profiles directly. The first command lists the emulator product with optional components. The second lists the core ARM64 phone product.

```sh
python -ISB -X utf8 tools/nu.py run android-system/Product.nu --arg full=1
python -ISB -X utf8 tools/nu.py run android-system/phone/Product.nu
```

The public profiles include Home, Files and Create. Setting `full=1` adds Oidar, Guard and Portal. Each package needs its own build. References to other installed applications are for interoperability. The public profiles omit personal game and app libraries.

- [Home](mobile/) contains the Android source, native adapter, manifest, menu programs and VM tests. [Shared code](shared/) includes the auku_ programs and portable policies. [android-system](android-system/) contains product code and selected integration fragments. Release fragments are separate from the base Home manifest.
- In a **disposable checkout**, `python -IB -X utf8 mobile/tools/refresh.py` regenerates Android vocabulary, test vectors, symbol fonts and the drawing data. It writes files under `mobile/assets` and `mobile/tests`. Review the changes before packaging.
- The [Home packer](mobile/tools/pack.py) targets Android platform 35, build-tools 35.0.1 and NDK 28.1.13356709. Set `ANDROID_HOME` and `JAVA_HOME`. Read `python -IB mobile/tools/pack.py --help` for the working directory, ABI and test options. Use a new external working directory. The packer rebuilds its own object directory.
- To build the native Android assistant, use the NDK CMake toolchain with [mobile/native](mobile/native/), define `LLAMA_SOURCE` as a compatible local llama.cpp source checkout and build target `auku` separately for each selected ABI. Supply `<work>/<ABI>/libauku.so`, the verified GGUF at `<work>/vendor/Qwen3-0.6B-Q8_0.gguf` and the Vosk inputs listed in [speech.py](mobile/tools/speech.py) under `<work>/vendor/speech`. The packer checks input digests. Native libraries, speech archives and model weights must be obtained separately.
- The packer signs with an external **test** PKCS#12 key named `private/nu-home.p12`, alias `nu-home`, at the local key root. It reads `NU_ANDROID_PASS` from the process environment. Keep keys, passwords and local build output outside this repository. A locally signed build has its own identity.
- [The AOSP templates](android/product/) require adaptation to a specific Android source branch and target. Complete firmware builds require the Android tree, approved vendor files, compatible hardware, package manifests and platform signing. The private release kit and its pinned inputs are absent. The scripts do not provide a complete firmware build from this checkout alone.

## Other platforms

| Area | Source and additional inputs |
| --- | --- |
| Desktop | [Studio](studio/) uses Python and PySide6. Desktop features depend on host services, optional model and speech helpers, and application assets. |
| Linux | [Build recipes](build/), [root filesystem overlay](overlay/) and [system programs](studio/System/) describe the Debian-based desktop. Image assembly requires matching Debian inputs, packages, a disposable build host and local release assets. |
| Windows | [Launcher](launcher/), [desktop host](desktop/windows/) and [Windows adapters](tools/app/) require a Windows toolchain, independently obtained runtime packages and local resources. |
| Raspberry Pi | [ARM64 desktop](pi-system/desktop/) and [board integration](production/pi/) cover the Pi 4 and Pi 5. Image creation also requires a compatible kernel, boot files and a separate build disk. |
| Portal | [Android host](portal/android/), [virtual machine](portal/engine/), [guest](portal/guest/) and [recipes](portal/build/) need a separate RISC-V toolchain and pinned upstream inputs. |

This is a source distribution. Some release automation targets a controlled build lab and expects immutable manifests or archives that are absent here. Review build scripts before running them. Use disposable working folders and virtual disks. Keep physical devices, accounts, private media and production keys out of a trial build.
