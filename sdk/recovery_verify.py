"""Explicit emergency credential verification, without cleanup or fallback."""
import hmac

def verify(primary, emergency):
    a=primary.load()
    b=emergency.load()
    if not isinstance(a,bytes) or not isinstance(b,bytes) or len(a)!=32 or len(b)!=32:
        raise ValueError('invalid recovery secret')
    if not hmac.compare_digest(a,b):
        raise ValueError('emergency credential mismatch')
    return True
