# 1.0.6 Credential policy prototype
Registry(key) creates an in-memory allowlist. enroll(blob,password) verifies the credential belongs to the vault. revoke(id) disables an enrolled credential, except the last active one. unlock(blob,password) checks policy before returning the key. IDs are SHA-256 of the wrapped credential, independent of PNG representation.

This is not cryptographic revocation: legacy unwrap and previously exported keys bypass it. Registry state is not persistent or authenticated and callers must protect administrative operations. For actual revocation of a compromised key, rotate archives and retire old copies. No existing formats changed.
