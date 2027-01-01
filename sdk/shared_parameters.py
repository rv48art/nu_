"""Versioned immutable shared schemas for standalone parameter blocks."""
import hashlib
from types import MappingProxyType
import parameter_codec as codec
from compact import varint, readvar

class Registry:
    def __init__(self, entries):
        table = {}
        for sid, version, defaults in entries:
            if any(type(x) is not int or not 1 <= x <= 0xffffffff for x in (sid, version)):
                raise ValueError('schema identity')
            key = (sid, version)
            if key in table: raise ValueError('duplicate schema')
            table[key] = tuple(codec.schema(defaults))
        self._table = MappingProxyType(table)

    def _resolve(self, sid, version):
        try: return self._table[sid, version]
        except KeyError: raise ValueError('unknown schema') from None

    def fingerprint(self, sid, version):
        defaults = self._resolve(sid, version)
        return hashlib.sha256(b'nu-schema-v1\0'+varint(sid)+varint(version)+codec.op.encode(defaults)).digest()

    def encode(self, sid, version, values):
        defaults = self._resolve(sid, version)
        return b'NS1'+varint(sid)+varint(version)+self.fingerprint(sid,version)+codec.encode(values,defaults)

    def decode(self, data):
        if not isinstance(data,bytes) or not data.startswith(b'NS1') or len(data)>1000100:
            raise ValueError('schema block')
        sid,p=readvar(data,3); version,p=readvar(data,p)
        defaults=self._resolve(sid,version)
        if data[p:p+32]!=self.fingerprint(sid,version): raise ValueError('schema mismatch')
        values=codec.decode(data[p+32:],defaults)
        if self.encode(sid,version,values)!=data: raise ValueError('noncanonical schema block')
        return sid,version,values
