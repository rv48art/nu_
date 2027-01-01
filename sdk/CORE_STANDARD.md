# HaruDots 1.0 core compatibility profile (RC36)
Scope: VM5/VM6, HDD3 and optional HDR1 binding, as documented in FORMAT.md. This profile freezes existing command assignments for the developer edition, not every historical file format or language semantic.

* Existing opcode IDs and registry v6 digest must not be reassigned. Incompatible semantics require a new format version.
* Alias extensions may reference existing operations only; they cannot introduce native code. Unknown registry digests are rejected by the bound loader.
* Operands and constants are distinct from opcode bytes. Visual glyphs are a representation, not a compression mechanism.
* Trusted execution requires an independently pinned publisher key and explicit trust policy. Legacy unsigned execution is not trusted execution.
* Linux x86-64 is the supported development target. Windows, ARM64, Bubblewrap isolation and independent audit are release gates for production use.
* No guarantee of full Python, JavaScript, C, Rust or Java compatibility. No arbitrary host calls in the VM.
