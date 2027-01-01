# Session renewal 1.0.48
managed_vault.renew_session retires the previous gate before validating volume, password and active registry entry. Returns a fresh keyless gate; start a new SessionMonitor explicitly. No automatic fallback. Existing operations still require their own authentication. Trusted in-process interface only; no physical hardware or OS locking validation.
