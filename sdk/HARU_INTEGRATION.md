# HaruDots 1.0.63 — Haru OS adapter

`haru_integration.protected_vault` is a context manager for trusted Python callers. Supply the same mount, password, registry, administrator secret, trusted digest, UUID, recovery provider and recovery parent required by Guardian. It yields an operation callable and the tuple of recovered directories. The callable accepts source, destination, and keyword flags decrypt and folder. It records activity and delegates to the monitored vault, which reauthenticates every operation. Leaving the context locks the gate, including on exceptions.

This is not an OS security boundary or remote AI API. The callable retains credentials in its closure; Python cannot guarantee memory erasure. Only trusted code may hold it. No Mesh, Bridge, privileged service, or hardware deployment is included. Integration tests mock Guardian and vault operations. Do not expose this callable to untrusted plugins.
