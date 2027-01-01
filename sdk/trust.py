"""Detached Ed25519 signatures with externally pinned public keys."""
import hashlib, json
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
import dictionary

def message(kind, payload):
    if kind not in ('release','dictionary','executable'): raise ValueError('signature domain')
    return b'HaruDots-signature-v1\0'+kind.encode()+b'\0'+hashlib.sha256(payload).digest()

def public_bytes(key):
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)

def sign(key, kind, payload):
    return key.sign(message(kind,payload))

def verify(public, kind, payload, signature):
    Ed25519PublicKey.from_public_bytes(public).verify(signature,message(kind,payload))

def trusted_dictionary(obj, signature, public):
    payload=dictionary.canonical(obj)
    verify(public,'dictionary',payload,signature)
    return dictionary.validate(obj,dictionary.digest(obj))
