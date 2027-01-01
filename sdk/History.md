# HaruDots 0.6 — Native scalar prototype
Install Python 3 and dependencies (`python -m pip install -r requirements.txt`), GCC or compatible compiler and make. Run `make`, then `python -m unittest discover -p 'test*.py'`.
Compile `python hdd.py compile demo.py example.hdd`; execute `python native_run.py example.hdd`. Use `--secure --poly` when compiling and `--secure` when running for authenticated encrypted containers. Optional `--public-key` and `--signature` verify Ed25519 signatures before unpacking. Use the existing `python hdd.py run` for full VM5 features.
Native C executor supports scalar integer and floating arithmetic, comparisons, branches, variables and sqrt/sin/cos. No strings, arrays, functions or floating floor division/modulo in native subset. Unsupported instructions fail closed. Native output formatting may differ from Python. The Python loader still handles compression and cryptography; raw native executable is not a container reader. Do not execute untrusted files outside an OS sandbox. No independent audit. Linux x86-64 tested only; other platforms and Rust implementation pending. No measured speedup claimed. Existing 16 MiB container limit remains. 

## 0.7 Geometry prototype
`python geometry.py encode mesh.json mesh.hd3 --bits 16 --secure`
`python geometry.py decode mesh.hd3 restored.json --secure`
JSON contains vertices (XYZ triples) and faces (zero-based triangle index triples). Omit --secure for plain files. Default --bits 0 preserves binary64 positions; 8/16/24 quantize each axis independently. Existing HDD3 container provides adaptive zlib and optional authenticated encryption with PolyCipher. Limits: 100000 vertices and triangles each. No materials, UVs, rigging, animation or Blender adapter yet. No independent audit.
Benchmark: 100x100 sampled sin(x)*cos(y) surface, 19602 triangles. Exact raw 357625 bytes, packed 169935; 16-bit raw 177673, packed 114032, max axis error 7.3984e-6 units. 28 regression tests passed.

## 0.8 Multimedia archive
`python media.py encode input.wav output.hdm --secure --poly`
`python media.py decode output.hdm restored.wav --secure`
Supports exact byte recovery of any media file up to 16 MiB minus 9 bytes. Chooses raw or reversible byte-delta representation by comparing complete unencrypted HDD3 container sizes. Optional AES-GCM and PolyCipher use existing container. No new audio/video codec, streaming, playback or transcoding. Synthetic one-second mono 44.1 kHz PCM sine WAV: 88244 bytes original, 5123 zlib, 5137 HDM. Synthetic gradient PNG: 864 original, 121 zlib, 136 HDM. Both recovered exactly. These examples do not establish superiority over standard compression. 32 regression tests passed. No independent audit.

## 0.9 PatternKey prototype
Install dependencies with `python -m pip install -r requirements.txt`.
Generate a credential on a mounted drive: `python patternkey.py generate /path/to/drive/personal.hkey`.
Create an independently password-wrapped copy of the same key: `python patternkey.py backup personal.hkey recovery.hkey`.
Export a dot image: `python patternkey.py image personal.hkey personal.png`.
Encrypt: `python patternkey.py seal personal.hkey document.txt document.hpf`.
Decrypt: `python patternkey.py unlock personal.png document.hpf restored.txt`.
The original PNG is required; camera scanning, rotation correction, folders, disk unlocking, revocation and hardware authentication are not implemented. The image contains a password-encrypted key, not a public identity. Backups share the underlying key; compromise requires re-encryption with a fresh key. Use a strong password. Maximum plaintext 64 MiB. No independent audit. Six new tests passed. Earlier components are included unchanged.

## 0.9.1 USBKey
On Linux, use GNOME Disks or another trusted disk utility to prepare a LUKS2 encrypted USB volume (formatting destroys existing data; back up first). Unlock and mount it. Run `python usbkey.py /path/to/mount` to check the mount, then `python usbkey.py /path/to/mount --provision` to generate a separately password-wrapped PatternKey. The utility refuses ordinary unencrypted mounts and non-USB devices. It does not format, mount or unmount disks, verify LUKS version or cipher settings, or automatically lock sessions. Keep independent recovery credentials. USB transport and mount verification tests use mocks; physical hardware testing is outstanding. Do not use this prototype as sole protection for important data. All 42 regression tests passed in the development environment.

## RC2 local AI API
See RELEASE.md for limits and example. JSON input via stdin, JSON result via stdout. Binary data uses standard Base64. Compile accepts source text. Encode/decode accept data. No arbitrary paths, execution or remote server.

## RC3
Native C VM supports numeric functions, recursion and isolated local variable frames (depth 32). Strings and arrays still require Python. Run `python benchmark.py` for raw VM5 versus compressed source comparisons. 56 tests passed on Linux x86-64; no independent audit.

## RC4 compact constants
The CLI compiler chooses VM6 only when smaller than VM5. VM6 changes integer pool entries from signed little-endian 64-bit to unsigned ZigZag LEB128; all other fields are unchanged. The loader expands VM6 to VM5 before execution. The local JSON API continues to emit VM5 for compatibility. Older loaders cannot read VM6. Native strings and arrays remain unsupported. No independent audit.

## RC5 native collections
Native C VM now supports strings, UTF-8 codepoint indexing and length, concatenation, nested arrays, negative indices and scalar mutation. Allocation uses an aligned 8 MiB arena with no reclamation during execution. UTF-8 counting assumes valid input; malformed UTF-8 validation and full semantic parity remain pending. Python remains required for compilation and container loading. This is not an OS sandbox. 64 tests passed on Linux x86-64.

## RC6
Native VM6 constant decoding without Python expansion; strict UTF-8 validation; JSON API retains VM5 compatibility. Container authentication and compilation still require Python. No independent audit.

## RC7
Run unencrypted HDD3 executables directly with `./native program.hdd`. Build with `make` (C compiler and zlib development headers required). See RELEASE.md.

## RC8 Lexicon
`python lexicon.py registry` lists the version-1 command IDs, PUA glyphs and operand types. `python lexicon.py assemble symbols.json symbols.hdd` assembles a symbol program. `./native symbols.hdd` prints 42. Add `--secure --poly` to assembly for encrypted output; use native_run.py --secure to load it. The JSON API adds `lexicon` and `assemble` operations. Symbols are one-byte opcode IDs in bytecode, not UTF-8 glyphs. Operands and constants remain separate. Aliases use Haru semantics, not full Python/JS/C semantics. XY/XYZ are address representations, not new compression. No new host calls or shared external functions. Native encrypted loading, garbage collection, cross-platform tests and independent audit remain pending.

## RC9
See RELEASE.md and EXTENSIONS.json. Use macros.assemble(spec) with version=1, dictionary=macros.digest(), constants and code. Extended symbols are U+E100 through U+E103.

## RC10
Direct numeric shared commands via directlex.assemble; see RELEASE.md.

## RC11
Version 3 direct registry adds ABS, MIN2, MAX2, CLAMP and DISTANCE2 (opcodes 132–136). Version 2 assembly remains supported. Run make and python -m unittest discover.

## RC12
Registry v4 adds TEXT_EQUAL (137), ARRAY_SUM (138), DOT2 (139), DISTANCE3 (140). Numeric reductions use binary64; text equality is exact, without normalization. Both runtimes tested.

## RC13
Seven direct numerical opcodes 141–147; dictionary v5. Population variance, binary64 reductions, stable sigmoid. Run make and python -m unittest discover -p "test*.py".

## RC14
See RELEASE.md and DIRECT_REGISTRY_V6.json. Matrix and vector operations return arrays; use indexing to read scalar results.

## RC15
See RELEASE.md for native memory reclamation and limits.

RC16 validated: build with `make -B` (C compiler, OpenSSL and zlib development libraries); run `python -m unittest discover -p 'test*.py'`. Native encrypted execution uses `./native --secure program.hdd` with exact password bytes supplied via stdin until EOF. Do not pass passwords as command-line arguments. Native PolyCipher is not supported.

## RC17
See RELEASE.md and dictionaries/*.json. Example: dictionary.assemble({'constants':[7],'code':[[1,0],['square'],[11],[0]]}, obj, trusted_digest). Returns VM bytecode. Dictionary aliases are resolved at assembly time.

## RC18
See RELEASE.md. Use binding.pack(raw, password, poly=True) for registry-bound encrypted bytecode. Native execution: supply password bytes on stdin with --secure.

## RC19
See frontend.py and RELEASE.md for restricted multilingual translation.

## RC20
See FORMAT.md for the draft executable format and RELEASE.md for changes. Build using make or CMake with GCC/Clang, OpenSSL and zlib.

## RC21
See RELEASE.md and SANITIZER_RESULTS.txt for validation scope.

## RC22
See RELEASE.md, SANITIZER_RESULTS.txt and RC22_BENCHMARK.json for validation and limitations.

## RC23
Build and install: `cmake -S . -B build && cmake --build build && cmake --install build --prefix /your/prefix`. The native executable is installed under bin/harudots-native; Python SDK remains in the source directory. Run `python runtime_benchmark.py` after `make` for process-level timings. See RELEASE.md.

## RC24
See RELEASE.md for portability workflow, installation and integrity checks. Verify SHA256SUMS with `sha256sum -c SHA256SUMS` from the extracted directory. Obtain the archive digest independently for authenticity; hashes alone do not authenticate a publisher.

## RC25 — current developer API
Earlier sections describe historical releases. Run `make` and `python -m unittest discover -p 'test*.py'` for current validation. The local API accepts JSON on stdin (`python api.py`). Example: `{"op":"compile_dialect","dialect":"javascript","source":"console.log(42);"}` returns base64 of a registry-bound executable. `registry` returns core and extended command dictionaries and the required digest. `assemble_extended` accepts a version 6 directlex program in the `program` field. Existing API operations remain compatible. No network or execution API is exposed. See RELEASE.md and FORMAT.md for scope and limits.

## RC26
Restricted Rust and Java output-expression dialects are now accepted by frontend.compile and the compile_dialect API. See RELEASE.md.

## RC27 detached signatures
`trust.py` signs SHA-256 payload digests with Ed25519 and distinct release/dictionary domains. Call `verify` with a separately trusted raw 32-byte public key; invalid signatures raise InvalidSignature. `trusted_dictionary` additionally validates the existing alias schema. This is opt-in, not enforced by legacy loaders. Never distribute private signing keys. The included release signature uses a one-time demonstration key, not an established publisher identity.

## RC28 trusted execution
Use `./native --trusted publisher.pub program.sig program.hdd` or `--trusted-secure` for encrypted programs (password on stdin as before). Public key and signature are raw 32 and 64 byte files. Generate signatures with `trust.sign(private_key, 'executable', program_bytes)`. Pin the public key independently. The native loader verifies the exact bytes in memory before parsing or decrypting. Legacy invocation remains unsigned; enforce trusted mode externally. No revocation or publisher infrastructure is supplied.

## RC29 publisher policy
Use publishers.Publishers(path) to add pinned raw public keys, save local registry, revoke identities and verify or execute signed programs. Registry must be protected by OS permissions; no concurrent writers or rollback protection. Native legacy modes bypass this Python policy.

## RC30 signed registry snapshots
` signed_registry.Registry(path, root)` accepts signed monotonic snapshots using a pinned Ed25519 root. `accept(snapshot, signature)` rejects stale sequences, removed identities and reversal of revocations. `execute` checks the current snapshot before invoking native trusted execution. Single writer only; protect local state with OS permissions. Restoring an old state file bypasses monotonic checks; no hardware counter or distributed revocation is provided.

## RC31
See RELEASE.md and isolated.py for the Linux resource-limited trusted execution API.

## RC32
See RELEASE.md for optional Bubblewrap isolation and limitations.

RC33: see RELEASE.md for POSIX registry writer locking and limitations.

## RC34
See RELEASE.md for protected registry reads and limits.

## RC35
See RELEASE.md for resource-limit validation and limitations.

Developer preview: see RELEASE.md for current validation status.

## Developer baseline validation
All 146 tests passed in three batches. See TEST_RESULTS.txt and RELEASE.md.

See VAULT.md for the 1.0.1 developer preview streaming file vault.

## 1.0.2 preview
See FOLDER_VAULT.md for folder snapshot commands and limitations.

## 1.0.3 recovery preview
See RECOVERY.md. Seven targeted recovery and vault tests passed; full regression not rerun.

## 1.0.4 rotation preview
See ROTATION.md. Nine targeted tests passed; historical full suite not rerun.

## 1.0.5 preview
See BULK_ROTATION.md. Eleven targeted tests passed; full historical suite not rerun.

## 1.0.6 preview
In-memory credential policy prototype; see CREDENTIALS.md. 13 targeted tests passed; historical full suite not rerun.

## 1.0.7 preview
See CREDENTIAL_STORE.md for authenticated persistent policy snapshots. 15 targeted tests passed; full historical suite not rerun.

## 1.0.8
See CREDENTIAL_GUARD.md for externally pinned credential updates.

## 1.0.9 preview
See ADMIN_RECOVERY.md. Four targeted tests passed (two new, two existing guard tests).

## 1.0.10 preview
See REGISTRY_RECOVERY.md for two-phase registry staging and recovery.

## 1.0.11 preview
See [PATTERN_SCAN.md](PATTERN_SCAN.md).

## Optical PatternKey 1.0.12 preview
See [OPTICAL.md](OPTICAL.md) for QR-based artwork embedding and scanning.

## 1.0.13
See ARTISTIC.md for the experimental circular carrier.

## 1.0.14
See OPTICAL_RELIABILITY.md for optical changes and limitations.

## 1.0.15 artwork localisation
See ARTWORK_SCAN.md.

## 1.0.16 camera preview
See CAMERA.md and CAMERA_TEST_RESULTS.txt.

## 1.0.17
Experimental frameless locator: see FRAMELESS.md.

## 1.0.18
Unified framed/frameless camera recognition. See UNIFIED_OPTICAL.md.

See AFFINE_OPTICAL.md for the 1.0.19 preview.

## 1.0.20
See OPTICAL_NOISE.md and NOISE_TEST_RESULTS.txt.

## 1.0.21
Camera input validation and frame budget fixes; see CAMERA_VALIDATION.md.

## 1.0.24 installation checkpoint
See INSTALL_124.md and setup_sdk.sh for automated local setup.

## 1.0.25
See STORAGE_125.md for USB credential authentication preview.

## 1.0.26
Managed storage API: see MANAGED_STORAGE.md.

## 1.0.27
One-shot managed file vault operations; see MANAGED_VAULT.md.

## 1.0.28
Managed folder operations: see MANAGED_FOLDER.md.

## 1.0.29
Optional LUKS identity preflight: see STORAGE_IDENTITY.md.

## 1.0.30
See VOLUME_BOUND.md for mandatory volume-bound managed operations.

## 1.0.31
Cooperative storage monitoring for managed file operations; see STORAGE_MONITOR.md.

## 1.0.32
See [monitored folders](FOLDER_MONITOR.md).

## 1.0.33
See STREAMING_133.md and STREAM_RESULTS.txt.

## 1.0.34
Direct authenticated folder extraction; see STREAMING_134.md.

## 1.0.35
Atomic no-replace folder publication on Linux; see ATOMIC_FOLDER.md and ATOMIC_RESULTS.txt.

## 1.0.36
Folder recovery durability: see DURABILITY.md and DURABILITY_RESULTS.txt.

## 1.0.37
See RECOVERY_STAGE.md for explicit interrupted extraction cleanup.

See RECOVERY_RECORDS.md for authenticated orphan cleanup.

Recovery startup: see STARTUP_RECOVERY.md.

## 1.0.40
Password-wrapped recovery secret: see ENCRYPTED_RECOVERY.md.

## 1.0.41
Non-destructive recovery migration: see MIGRATION.md.

See HARDWARE_PROVIDER.md for experimental 1.0.42 provider.

## 1.0.43
See TPM_STORE.md for persistent TPM credential adapter.

## 1.0.44
See ATOMIC_TPM.md for atomic TPM provisioning and limitations.

## 1.0.45
See EMERGENCY_VERIFY.md for explicit emergency credential verification.

## 1.0.46
See SESSION_GUARD.md for cooperative session locking.

## 1.0.47
Background session monitoring: see SESSION_MONITOR.md.

1.0.48: See SESSION_RENEWAL.md.

1.0.49: optional storage event watcher; see STORAGE_EVENTS.md.

## 1.0.50
Optional targeted storage events: see TARGET_EVENTS.md.

See TOPOLOGY.md for 1.0.51 storage topology support.

## 1.0.52
See TPM_REPAIR.md for explicit interrupted TPM publication repair.

See SECURITY_CONFIG.md for 1.0.53 managed session configuration.

## 1.0.54
See GUARDIAN_SERVICE.md for the in-process Guardian lifecycle.

## 1.0.55
See CANCELLABLE_RECOVERY.md and CANCEL_RESULTS.txt.

## 1.0.56
Opt-in Guardian foreground runner and systemd user unit; see GUARDIAN_DAEMON.md.

## 1.0.57
Encrypted Guardian credentials: see ENCRYPTED_SERVICE.md.

See DEPLOYMENT.md for 1.0.58 opt-in unit management.

Latest validation: REGRESSION_159.md.

## 1.0.60
See REGRESSION_160.md for validation scope.

## 1.0.61
Optical and encryption regression: see REGRESSION_161.md.

## 1.0.62
Storage and recovery regression: see REGRESSION_162.md.

## 1.0.63
Trusted Haru OS vault adapter: see HARU_INTEGRATION.md.

## 1.0.64
Restricted trusted-host dispatcher: see BRIDGE_PERMISSIONS.md.

See BRIDGE_IPC.md for 1.0.65.

## nu_ 1.0.66
Formerly HaruDots; see NU_166.md for revocable Bridge permissions.

## nu_ 1.0.67
See NU_167.md for persistent permission revocation.

## nu_ 1.0.67
Persistent Bridge permissions: see NU_167.md. 15 targeted tests passed.

## nu_ 1.0.68
See NU_168.md.

See NU_169.md for optional anchored Bridge policy verification.

See NU_170.md for persistent trust reference.

See NU_171.md for authenticated recovery.

## nu_ 1.0.72
See NU_172.md for durable journal and startup recovery.

See NU_173.md for opt-in revocation-only recovery.

## nu_ 1.0.74
See NU_174.md for experimental PolyMorph encoding.

## nu_ 1.0.75
See NU_175.md for experimental extended operand encoding.

# nu_ 1.0.76
Exact finite Decimal tuple encoding using three independently optimised integer blocks. Preserves signed zero and trailing zeros. Coefficients limited to 0..2147483647, exponents to +/-1000000. 19 targeted tests passed. 100 repeated 123.45 values encode to 14 bytes including headers. Not integrated into VM.

nu_ 1.0.77: 54 deterministic SVG glyphs, nine visual families. Extended IDs use eight-bit offsets from 256; family outlines are visual aliases. 22 targeted tests passed after correcting initial nine-dot rendering. No VM or default parameter changes. No optical recognition testing.

See NU_178.md for experimental parameter compression.

See NU_180.md for compound aliases.

See NU_181.md for compact compound instructions.

See NU_182.md for compressed executable transport.

See NU_183.md for native NP1 support.

See NU_184.md for native canonical parameter validation.

See NU_185.md for experimental versioned shared parameter blocks.

See NU_186.md for the experimental NP2 Python adapter.

Native NP2 preview: see NU_187.md.

See NU_188.md for native schema directory and signed NP2 execution.

See NU_189.md for automatic program minimisation.
