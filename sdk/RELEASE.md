# 1.0.14 optical reliability preview
Radial scanning now searches 1,440 orientations at quarter-degree intervals using NumPy sampling. The original format is unchanged. QR scanning retries four rotations and Otsu thresholding, collecting distinct valid payloads and rejecting ambiguity among detected candidates. The earlier QR failures did not reproduce on the initial rerun; the underlying cause is not established. Seven targeted tests passed, including four non-right-angle rotations of a real password-wrapped credential. This is not a guarantee of arbitrary-angle, perspective, physical camera or multi-marker recognition. Full historical regression not rerun. NumPy is required for radial scanning.

## 1.0.15 preview
Six targeted tests passed; full suite not rerun. See ARTWORK_SCAN.md.

## 1.0.16
Added local camera adapter and frame sequence scanning. Eight targeted tests passed; physical camera and full regression suite not tested.

## 1.0.17
11 targeted tests passed; physical validation pending.

## 1.0.18 preview
13 targeted optical tests passed; physical camera and full regression pending.

1.0.19: experimental affine correction; see AFFINE_TEST_RESULTS.txt.

## 1.0.20
Local contrast fallback; targeted optical tests only.

## 1.0.21
11 targeted tests passed; full historical regression not rerun.

## 1.0.24
Automated local SDK setup and smoke validation; existing environment tested.

## 1.0.25
Added storageauth.py and targeted tests.

## 1.0.26
Managed storage policy integration; ten targeted tests passed.

## 1.0.27 preview
Seven targeted tests passed; physical hardware and full suite not tested.

## 1.0.28
Five targeted tests passed; see MANAGED_FOLDER_RESULTS.txt.

## 1.0.29
Storage identity preflight; 12 targeted tests passed.

## 1.0.30
Volume-bound managed operations; 11 targeted tests passed.

## 1.0.31
10 targeted tests passed; physical hardware and full regression untested.

## 1.0.32
Monitored folder operations; ten targeted tests passed.

## 1.0.34
11 targeted tests passed; full suite not rerun.

## 1.0.35
14 targeted tests passed; crash durability remains pending.

## 1.0.36
Added fsync before and after atomic folder publication. 11 targeted tests passed.

## 1.0.37
Named recovery staging and explicit orphan cleanup; 14 targeted tests passed.

## 1.0.38
Optional authenticated recovery records; nine targeted tests passed.

## 1.0.39
Local recovery secret storage and explicit startup cleanup; eight targeted tests passed. See STARTUP_RECOVERY.md.

## 1.0.40
Nine targeted tests passed; TPM and full regression pending.

## 1.0.41
Recovery migration; eight targeted tests passed.

1.0.42: experimental hardware credential adapter; mocked tests only.

1.0.43: persistent TPM adapter; 11 targeted tests passed with mocked hardware.

1.0.44: atomic no-overwrite TPM publication; 13 targeted tests passed.

1.0.45: emergency credential verification; 17 targeted tests passed.

1.0.46: optional cooperative session gate; ten targeted tests passed.

## 1.0.47
Added SessionMonitor and four targeted tests.

1.0.48: Authenticated session renewal; 10 targeted tests passed.

1.0.50: optional device-name event filter; eight targeted tests passed.

1.0.51: verified topology-based event watcher setup; 17 targeted tests passed.

## 1.0.52
18 targeted tests passed; TPM mocked.

1.0.53: validated configuration and managed monitor lifecycle; 18 targeted tests passed.

1.0.54: Guardian lifecycle integration; targeted tests in GUARDIAN_RESULTS.txt.

## 1.0.55
Cooperative Guardian recovery cancellation; 14 targeted tests passed.

## 1.0.56
Guardian daemon prototype; nine targeted tests passed.

## 1.0.57
Encrypted systemd user credential provisioning.

1.0.58: opt-in Guardian unit management.

## 1.0.59
Validation snapshot; see REGRESSION_159.md.

## 1.0.60
131 tests passed across two disjoint module groups.

## 1.0.61
Validation-only release; see REGRESSION_161.md.

## 1.0.62
67 targeted tests passed; no runtime changes.

## 1.0.63
Added in-process protected vault adapter; 12 targeted tests passed.

1.0.64: explicit operation grants; IPC not implemented.

1.0.65: restricted connected Unix socket handler; nine targeted tests passed.

## nu_ 1.0.66
Revocable in-memory Bridge grants; 13 targeted tests passed.

## 1.0.67
Persistent Bridge policy; 18 targeted tests passed.

## nu_ 1.0.67
Persistent Bridge permissions: see NU_167.md. 15 targeted tests passed.

1.0.68: protected local listener; 15 targeted tests passed.

## nu_ 1.0.69
Optional external policy digest verification; 13 targeted tests passed.

1.0.70: persistent trust reference; 12 targeted tests passed.

1.0.71: authenticated recovery record API; eight targeted tests.

## 1.0.72
Durable journal; 11 targeted tests passed. See NU_172.md.

## 1.0.73
Revocation-only recovery; 12 targeted tests passed.

## 1.0.74
Experimental PolyMorph catalog and unsigned operand codec; nine targeted tests passed.

## 1.0.75
Extended signed operand blocks; 14 targeted tests passed.

# nu_ 1.0.76
Exact finite Decimal tuple encoding using three independently optimised integer blocks. Preserves signed zero and trailing zeros. Coefficients limited to 0..2147483647, exponents to +/-1000000. 19 targeted tests passed. 100 repeated 123.45 values encode to 14 bytes including headers. Not integrated into VM.

nu_ 1.0.77: 54 deterministic SVG glyphs, nine visual families. Extended IDs use eight-bit offsets from 256; family outlines are visual aliases. 22 targeted tests passed after correcting initial nine-dot rendering. No VM or default parameter changes. No optical recognition testing.
# nu_ 1.0.78
Experimental schema-bound signed integer parameter codec chooses full, sparse mask or all-default mode by total block length. Schema must be supplied identically by trusted caller; schema distribution cost excluded. No VM integration. 25 targeted tests passed. 100 distinct defaults: 103 to 1 byte; one changed parameter: 103 to 17 bytes.

1.0.80: versioned compound aliases and branch relocation.

## 1.0.81
Compact compound instructions in Python and C; 31 targeted tests passed.
# nu_ 1.0.82
NP1 executable transport separates opcode and operand streams, with an implicit zero-default schema. Chooses NP1 only when smaller than VM5/VM6 including all headers. Python run adapter reconstructs exact VM5 before dispatch. Branch indices unchanged. Native NP1 decoding and arbitrary shared schemas not implemented. 15 targeted tests passed; not a full regression.

## 1.0.83
Native NP1 loader; 18 targeted tests passed.

1.0.84: native canonical parameter mode validation.

## 1.0.85
Standalone Python shared schema registry; 13 targeted tests passed.

1.0.86: NP2 shared executable schema adapter; 16 targeted tests.

1.0.87: native NP2 preview, nine targeted tests.

1.0.88: native schema directory and signed/secure NP2 integration; seven targeted tests passed.

## 1.0.89
Automatic conservative pair fusion and transport selection. See NU_189.md.
