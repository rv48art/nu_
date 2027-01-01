"""Local credential allowlist. Revocation is policy-only, not cryptographic erasure."""
import hashlib, hmac
import patternkey

def fingerprint(blob):
    if len(blob)!=80 or blob[:4]!=b'HPK1': raise ValueError('invalid credential')
    return hashlib.sha256(blob).hexdigest()

class Registry:
    def __init__(self, key):
        if len(key)!=32: raise ValueError('invalid vault key')
        self._check=hmac.digest(key,b'HaruDots credential registry v1','sha256').hex()
        self.entries={}
    def enroll(self,blob,password):
        ident=fingerprint(blob)
        key=patternkey.unwrap(blob,password)
        if not hmac.compare_digest(self._check,hmac.digest(key,b'HaruDots credential registry v1','sha256').hex()): raise ValueError('different vault')
        if ident in self.entries: raise ValueError('already registered')
        self.entries[ident]='active'
        return ident
    def revoke(self,ident):
        if self.entries.get(ident)!='active': raise ValueError('not active')
        if list(self.entries.values()).count('active')<=1: raise ValueError('last active credential')
        self.entries[ident]='revoked'
    def unlock(self,blob,password):
        if self.entries.get(fingerprint(blob))!='active': raise ValueError('credential not authorised')
        key=patternkey.unwrap(blob,password)
        if not hmac.compare_digest(self._check,hmac.digest(key,b'HaruDots credential registry v1','sha256').hex()): raise ValueError('different vault')
        return key
