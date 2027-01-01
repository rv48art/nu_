"""Optional registry binding inside the executable container."""
import directlex
import secure
from lexicon import NAMES


def _version(raw):
    # Inspect instruction boundaries only. Constant bytes and varints are data.
    version = 6
    for offset in directlex.instruction_offsets(raw):
        op = raw[offset]
        if 153 <= op <= 157:
            version = 7
        elif op >= len(NAMES) and not 128 <= op <= 152:
            raise ValueError('opcode')
    return version


def _header(version):
    return b'HDR1' + bytes.fromhex(directlex.digest(version))


def pack(raw, password=None, poly=False):
    return secure.pack(_header(_version(raw)) + raw, 1, password, poly)


def unpack(blob, password=None):
    kind, raw = secure.unpack(blob, password, password is not None)
    if kind != 1 or raw[:36] not in (_header(6), _header(7)):
        raise ValueError('registry mismatch')
    program = raw[36:]
    if _version(program) == 7 and raw[:36] != _header(7):
        raise ValueError('registry mismatch')
    return program
