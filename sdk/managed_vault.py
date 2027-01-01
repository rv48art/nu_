"""One-shot managed file operations; no key returned to caller."""
from storageauth import read_credential
from patternkey import unwrap
from credentials import fingerprint
from credential_guard import locked, checked
from vault import transform
import foldervault
from storage_identity import require as require_volume

def operate(mount, password, registry_path, administrator_secret, expected_digest, source, destination, *, decrypt=False, folder=False, expected_uuid=None):
    if type(decrypt) is not bool or type(folder) is not bool:
        raise ValueError('invalid operation')
    if expected_uuid is not None:
        require_volume(mount, expected_uuid)
    blob = read_credential(mount)
    key = unwrap(blob, password)
    try:
        with locked(registry_path):
            registry = checked(registry_path, administrator_secret, key, expected_digest)
            if registry.entries.get(fingerprint(blob)) != 'active':
                raise ValueError('Credential not authorised')
            if expected_uuid is not None:
                require_volume(mount, expected_uuid)
            if folder:
                (foldervault.unlock if decrypt else foldervault.seal)(source, destination, key)
            else:
                transform(source, destination, key, decrypt)
    finally:
        del key


def operate_bound(mount, password, registry_path, administrator_secret, expected_digest, source, destination, *, expected_uuid, decrypt=False, folder=False):
    """Require a volume identity; legacy operate remains compatible."""
    from storage_identity import canonical
    expected_uuid = canonical(expected_uuid)
    return operate(mount, password, registry_path, administrator_secret, expected_digest, source, destination, decrypt=decrypt, folder=folder, expected_uuid=expected_uuid)


def operate_monitored(mount, password, registry_path, administrator_secret, expected_digest, source, destination, *, expected_uuid, decrypt=False, folder=False, session=None):
    """One-shot file operation with cooperative volume checks per chunk."""
    from storage_identity import canonical
    expected_uuid = canonical(expected_uuid)
    if type(decrypt) is not bool or type(folder) is not bool: raise ValueError('invalid operation')
    def guard():
        if session is not None: session.check()
        require_volume(mount, expected_uuid)
    guard()
    blob = read_credential(mount)
    key = unwrap(blob, password)
    try:
        with locked(registry_path):
            registry = checked(registry_path, administrator_secret, key, expected_digest)
            if registry.entries.get(fingerprint(blob)) != 'active':
                raise ValueError('Credential not authorised')
            if folder:
                (foldervault.unlock if decrypt else foldervault.seal)(source,destination,key,guard=guard)
            else:
                transform(source, destination, key, decrypt, guard=guard)
    finally:
        del key


def renew_session(previous, mount, password, registry_path, administrator_secret, expected_digest, *, expected_uuid, timeout=300):
    """Retire the old gate; issue a fresh keyless gate after full authentication."""
    from session_guard import SessionGate
    from storage_identity import canonical
    previous.lock()
    expected_uuid = canonical(expected_uuid)
    def verify(): require_volume(mount, expected_uuid)
    verify()
    blob = read_credential(mount)
    key = unwrap(blob, password)
    try:
        with locked(registry_path):
            registry = checked(registry_path, administrator_secret, key, expected_digest)
            if registry.entries.get(fingerprint(blob)) != 'active':
                raise PermissionError('Credential not authorised')
            return SessionGate(verify, timeout)
    finally:
        del key
