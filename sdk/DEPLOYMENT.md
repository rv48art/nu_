
# Guardian deployment 1.0.58
Install SDK at ~/.local/share/harudots and run setup_sdk.sh first. Run python3 guardian_deploy.py install, status, or remove. Install copies the unit exclusively and reloads systemd; it never starts or enables it. Remove stops and disables the matching unit, leaving SDK and credentials intact. Trusted home paths required. If reload fails, the copied unit remains for inspection. Actual systemd operations are mocked in tests.
