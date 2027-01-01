"""Opt-in revocation-only journal: strict subset transitions cannot cycle."""
import hashlib, json
from dataclasses import asdict
from bridge_recovery import RecoveryJournal
from bridge_persistent import PersistentBridge

class RevocationJournal(RecoveryJournal):
    def authorize(self, previous, intended):
        # Recovery must verify the record without reauthorizing a transition.
        raise PermissionError('use authorize_revocation')

    def authorize_revocation(self, remaining):
        remaining = frozenset(remaining)
        def action(fd):
            previous = self.reference()
            reader = PersistentBridge(self.bridge.operate, self.bridge.directory,
                                      trusted_digest=lambda: previous)
            current = reader._read(fd)
            if not remaining < current:
                raise PermissionError('strict revocation required')
            data = json.dumps([asdict(g) for g in sorted(remaining,key=repr)]).encode()
            intended = hashlib.sha256(data).digest()
            return RecoveryJournal.authorize(self, previous, intended)
        return self.bridge._transaction(action)

    def recover(self, record):
        # Separate HMAC domain by deriving a dedicated key at construction.
        return RecoveryJournal(self.bridge,self.reference,self.key).recover(record)

    def __init__(self, bridge, reference, key):
        import hmac
        if type(key) is not bytes or len(key)!=32: raise ValueError('32-byte key required')
        super().__init__(bridge,reference,hmac.digest(key,b'nu-revocation-only-v1','sha256'))
