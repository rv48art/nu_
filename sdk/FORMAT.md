# HaruDots core wire format — RC20 draft
All fixed-width numbers are little endian. Byte offsets start at zero.

## VM5 / VM6
Three ASCII magic bytes, followed by canonical unsigned LEB128 constant count (0–4096). Each constant starts with a tag: 0 signed integer, 1 UTF-8 string, 2 IEEE binary64 finite float. VM5 integers are signed 64-bit little endian; VM6 integers use unsigned LEB128 of zigzag signed value (maximum 10 bytes). INT64_MIN is excluded by the execution engines. Strings have canonical unsigned LEB128 byte length then UTF-8 bytes (maximum 4096 bytes for constants). Floats occupy eight bytes. The rest of the file is instructions, one opcode byte followed by an unsigned LEB128 operand only for opcodes 1,2,3,12,13,14,16. Branch targets are zero-based instruction indices. See LEXICON.json and DIRECT_REGISTRY_V6.json for command assignments. Native executable limit 1 MiB, 100000 decoded instructions, 4096 slots and stack entries, 32 call frames, 8 MiB managed heap, 100000 execution steps. Native ordinary operands use at most four LEB128 bytes; Python decoder supports five, but valid bounded operands fit both. No host calls.

## HDD3
Bytes 0–3 ASCII HDD3; byte 4 kind (0 data, 1 executable); byte 5 flags (bit 0 zlib compression, bit 1 encryption, bit 2 PolyCipher, requiring bit 1); bytes 6–9 decoded payload size (uint32). Unencrypted payload starts at 10. Encrypted header additionally contains 16-byte salt at 10 and 12-byte nonce at 26; ciphertext starts at 38 and ends with a 16-byte GCM tag. Entire 38-byte header is AAD. Scrypt N=32768,r=8,p=1 derives 32 bytes from UTF-8 password; HKDF-SHA256 with same salt and ASCII info `HaruDots3 keys` expands to 64 bytes. First 32 bytes AES-256-GCM key, remaining 32 permutation key. Compression precedes permutation and encryption. PolyCipher sorts byte values by HMAC-SHA256 of little-endian uint64 block index plus byte value, using 4096-byte blocks; decoding inverts mapping. It is not independent cryptographic protection. Python container limit 16 MiB; native decoded container limit 1 MiB. Secure native mode requires encrypted input and reads password bytes to EOF on stdin (1–1024 bytes).

## Optional registry binding
Decoded executable payload may start with ASCII HDR1 and 32 raw SHA-256 digest bytes, then VM5/VM6. Digest is over version 6 directlex.registry canonical JSON (sorted keys, compact separators). Native loader checks against built-in digest. Unencrypted binding is not authentication. Legacy unbound programs remain accepted.

This draft covers the current executable path, not all historical formats, streaming archives, credentials or every opcode semantic. It is not a frozen interoperability standard.

## RC25 compatibility policy
Existing opcode assignments and registry version 6 digest are unchanged. New API operations emit HDR1-bound HDD3 containers; legacy API operations retain their original formats. Unknown dictionary digests must be rejected. Future semantic changes require new version identifiers rather than silently reassigning existing commands. This remains a draft, not a fully frozen standard.

RC28 executable detached signature: Ed25519 over ASCII `HaruDots-signature-v1`, NUL, ASCII `executable`, NUL, and the 32-byte SHA-256 digest of the exact executable file. Raw 64-byte signature and independently pinned raw 32-byte public key.
