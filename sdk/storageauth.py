"""Read an existing USB PatternKey without exporting it to disk."""
import os, stat, getpass, argparse
from usbkey import verify_mount
from patternkey import unwrap

def read_credential(mount):
    root = verify_mount(mount)
    d = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if verify_mount(mount) != root or os.fstat(d).st_dev != root.stat().st_dev:
            raise ValueError('Mount changed')
        fd = os.open('personal.hkey', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=d)
        with os.fdopen(fd, 'rb') as f:
            s = os.fstat(f.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_size != 80 or s.st_dev != os.fstat(d).st_dev or s.st_mode & 0o077:
                raise ValueError('Unsafe credential file')
            blob = f.read(81)
        if len(blob) != 80 or blob[:4] != b'HPK1':
            raise ValueError('Invalid credential')
        return blob
    finally:
        os.close(d)

def authenticate(mount, password):
    return unwrap(read_credential(mount), password)

def authenticate_managed(mount, password, registry_path, administrator_secret, expected_digest):
    """Require a trusted registry snapshot and an active credential."""
    from credential_guard import read
    from credentials import fingerprint
    blob = read_credential(mount)
    key = unwrap(blob, password)
    registry = read(registry_path, administrator_secret, key, expected_digest)
    if registry.entries.get(fingerprint(blob)) != "active":
        raise ValueError("Credential not authorised")
    return key

def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('mount'); a=p.parse_args()
    authenticate(a.mount, getpass.getpass('PatternKey password: '))
    print('Credential authenticated; no key exported.')
if __name__ == '__main__': main()
