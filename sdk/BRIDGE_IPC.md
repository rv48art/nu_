# Bridge IPC 1.0.65
Linux connected Unix socket handler, SO_PEERCRED UID allowlist, one EOF-terminated JSON request, 8192-byte limit, two-second receive deadline, duplicate-key rejection and generic responses. Host must supply a trusted listener and separate UID; same UID is not isolation. Filesystem races and operation cancellation remain unresolved. No listener installed.
