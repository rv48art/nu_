"""Administrator-authenticated recovery of a previously approved policy digest."""
import hashlib, hmac
from bridge_persistent import PersistentBridge

class RecoveryJournal:
    def __init__(self, bridge, reference, key):
        if type(key) is not bytes or len(key)!=32: raise ValueError('32-byte key required')
        self.bridge, self.reference, self.key = bridge, reference, key
    def authorize(self, previous, intended):
        if any(type(x) is not bytes or len(x)!=32 for x in (previous,intended)): raise ValueError('invalid digest')
        body=previous+intended
        return body+hmac.digest(self.key,b'nu-policy-recovery-v1\0'+body,'sha256')
    def recover(self, record):
        if type(record) is not bytes or len(record)!=96: raise ValueError('invalid record')
        old,new=record[:32],record[32:64]
        if not hmac.compare_digest(record,self.authorize(old,new)): raise PermissionError('invalid authorization')
        def action(fd):
            # Reuse the protected policy reader and validate the exact intended bytes.
            verifier=PersistentBridge(self.bridge.operate,self.bridge.directory,trusted_digest=lambda:new)
            verifier._read(fd)
            current=self.reference()
            if hmac.compare_digest(current,new): return False
            if not hmac.compare_digest(current,old): raise PermissionError('stale recovery record')
            self.reference.publish(new,previous=old)
            return True
        return self.bridge._transaction(action)
