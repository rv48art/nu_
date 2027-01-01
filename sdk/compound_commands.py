"""nu_ OS compound source. Schema 1 expands, schema 2 emits native opcodes."""
import hashlib
import json

import directlex
from geometric_commands import PATTERNS
from lexicon import NAMES

COMPOUNDS = {name: pair for _, name, _, pair in directlex.COMPOUND.values()}
_IDS = {row[1]: i for i, row in directlex.COMPOUND.items()}
_PAIRS = {row[3]: i for i, row in directlex.COMPOUND.items()}
_VERSIONS = {1: 6, 2: 7}


def digest(version=1):
    """The no-argument digest stays byte-for-byte compatible with 1.0.80."""
    if type(version) is not int or version not in _VERSIONS:
        raise ValueError('compound version')
    data = [version, directlex.digest(_VERSIONS[version]), COMPOUNDS]
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def schema(version=2):
    return {'compound_version': version, 'compound_dictionary': digest(version),
            'version': _VERSIONS[version], 'dictionary': directlex.digest(_VERSIONS[version])}


def _resolve(symbol):
    if type(symbol) is int:
        return symbol
    if isinstance(symbol, str):
        if symbol in PATTERNS:
            return PATTERNS[symbol]
        if symbol in NAMES:
            return NAMES.index(symbol)
        if len(symbol) == 1 and 0xe000 <= ord(symbol) < 0xf000:
            return ord(symbol) - 0xe000
    raise ValueError('unknown command')


def assemble(spec):
    """Lower once from source indices. Never fold across an entry into row two."""
    version = spec.get('compound_version')
    expected = schema(version)
    if type(spec.get('version')) is not int or any(spec.get(k) != v for k, v in expected.items()):
        raise ValueError('compound dictionary mismatch')
    code = spec['code']
    if not isinstance(code, list) or not 1 <= len(code) <= 65536:
        raise ValueError('code limit')

    # Validate all incoming edges before deciding which pairs can be combined.
    source = []
    targets = set()
    for row in code:
        if not isinstance(row, list) or not row:
            raise ValueError('row')
        op = row[0]
        if isinstance(op, str) and op in _IDS:
            if len(row) != 1:
                raise ValueError('compound arity')
            # Keep the symbol for schema 1 so an unregistered numeric ID cannot
            # masquerade as an old alias.
            source.append([op if version == 1 else _IDS[op]])
            continue
        op = _resolve(op)
        if op in (12, 13, 14):
            if len(row) != 2 or type(row[1]) is not int or not 0 <= row[1] < len(code):
                raise ValueError('branch target')
            targets.add(row[1])
        source.append([op, *row[1:]])

    starts = {}
    rows = []
    i = 0
    while i < len(source):
        starts[i] = len(rows)
        row = source[i]
        if version == 1 and row[0] in COMPOUNDS:
            rows.extend([op] for op in COMPOUNDS[row[0]])
        elif (version == 2 and i + 1 < len(source) and i + 1 not in targets
              and len(row) == len(source[i + 1]) == 1
              and (row[0], source[i + 1][0]) in _PAIRS):
            rows.append([_PAIRS[row[0], source[i + 1][0]]])
            i += 1
        else:
            rows.append(row)
        if len(rows) > 65536:
            raise ValueError('expanded code limit')
        i += 1
    for row in rows:
        if row[0] in (12, 13, 14):
            row[1] = starts[row[1]]
    return directlex.assemble(dict(version=expected['version'], dictionary=expected['dictionary'],
                                   constants=spec['constants'], code=rows))


FUSED_IDS = dict(_IDS)


def fused_digest(dictionary=None):
    data = [2, dictionary or directlex.digest(7), COMPOUNDS, FUSED_IDS]
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def assemble_fused(spec):
    h = spec.get('dictionary')
    if (type(spec.get('version')) is not int or spec['version'] != 7
        or h not in (directlex.digest(7), directlex.sdk_digest())
        or type(spec.get('compound_version')) is not int or spec['compound_version'] != 2
        or spec.get('compound_dictionary') != fused_digest(h)):
        raise ValueError('dictionary mismatch')
    code = spec['code']
    if not isinstance(code, list) or not 1 <= len(code) <= 65536:
        raise ValueError('code limit')
    rows = []
    for row in code:
        if not isinstance(row,list) or not row:
            raise ValueError('row')
        op = row[0]
        if isinstance(op,str) and op in FUSED_IDS:
            op = FUSED_IDS[op]
        else:
            op = _resolve(op)
        rows.append([op,*row[1:]])
    return directlex.assemble(dict(spec, code=rows))
