"""Versioned shared commands, one byte each on disk."""
import hashlib,json,lexicon,constants,macros
from compact import readvar
from language5 import ARG
IDS={256:128,257:129,258:130,259:131}
EXTRA={260:(132,"abs",1),261:(133,"min2",2),262:(134,"max2",2),263:(135,"clamp",3),264:(136,"distance2",4)}
MORE={265:(137,"text_equal",2),266:(138,"array_sum",1),267:(139,"dot2",4),268:(140,"distance3",6)}
NEXT={269:(141,"array_mean",1),270:(142,"array_min",1),271:(143,"array_max",1),272:(144,"array_variance",1),273:(145,"dot3",6),274:(146,"relu",1),275:(147,"sigmoid",1)}
MATRIX={276:(148,"cross3",2),277:(149,"normalize3",1),278:(150,"matmul",2),279:(151,"transpose",1),280:(152,"softmax",1)}
# Logical ID -> (wire opcode, source symbol, input count, v6 expansion).
COMPOUND = {
    281: (153, "arc:relu-square", 1, (274, 256)),
    282: (154, "arc:square-sqrt", 1, (256, 25)),
    283: (155, "wave:sum3-relu", 3, (258, 274)),
    284: (156, "wave:dot3-relu", 6, (273, 274)),
    285: (157, "ring:mean-relu", 1, (269, 274)),
}

def registry(version=2):
    if type(version) is not int or not 2 <= version <= 7:
        raise ValueError('registry version')
    commands = [dict(id=i, opcode=op, name=macros.COMMANDS[i][0],
                     inputs=macros.COMMANDS[i][1], outputs=1) for i, op in IDS.items()]
    for since, group in enumerate((EXTRA, MORE, NEXT, MATRIX), start=3):
        if version >= since:
            commands.extend(dict(id=i, opcode=op, name=name, inputs=n, outputs=1)
                            for i, (op, name, n) in group.items())
    if version == 7:
        commands.extend(dict(id=i, opcode=op, name=name, inputs=n, outputs=1, expansion=list(pair))
                        for i, (op, name, n, pair) in COMPOUND.items())
    # This original description is part of the dictionary hash.
    return dict(version=version, commands=commands,
                semantics='numeric only; hypot and mean use overflow-resistant floating point; sum3 right associative')


def digest(version=2):
    data = json.dumps(registry(version), sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(data.encode()).hexdigest()


def instruction_offsets(raw):
    """Walk VM5/6 instruction boundaries without mistaking payload bytes for opcodes."""
    if len(raw)>constants.MAX or raw[:3] not in (b'VM5', b'VM6'):
        raise ValueError('bytecode')
    count, p = readvar(raw, 3)
    if count>4096:
        raise ValueError('constant pool')
    for _ in range(count):
        if p>=len(raw):
            raise ValueError('truncated constant')
        kind = raw[p]
        p += 1
        if kind == 1:
            size, p = readvar(raw, p)
            p += size
        elif kind == 0 and raw[2] == ord('6'):
            _, p = constants.readuv(raw, p)
        elif kind in (0, 2):
            p += 8
        else:
            raise ValueError('constant type')
        if p>len(raw):
            raise ValueError('truncated constant')
    while p<len(raw):
        op = raw[p]
        yield p
        p += 1
        if op in ARG:
            _, p = readvar(raw, p)


def assemble(spec):
    version = spec.get('version')
    if spec.get('dictionary') != digest(version) and not (version == 7 and spec.get('dictionary') == sdk_digest()):
        raise ValueError('dictionary mismatch')
    ids = {c['id']: c['opcode'] for c in registry(version)['commands']}
    rows, replacements = [], {}
    for i, row in enumerate(spec['code']):
        if not isinstance(row, list) or not row:
            raise ValueError('row')
        op = row[0]
        if isinstance(op, str) and len(op) == 1:
            op = ord(op) - 0xe000
        if type(op) is int and op in ids:
            if len(row) != 1:
                raise ValueError('arity')
            # A one-byte placeholder keeps branch indices stable through core assembly.
            replacements[i] = ids[op]
            rows.append([19])
        else:
            rows.append(row)
    raw = bytearray(lexicon.assemble(dict(version=1, constants=spec['constants'], code=rows)))
    for i, p in enumerate(instruction_offsets(raw)):
        if i in replacements:
            raw[p] = replacements[i]
    return bytes(raw)


# The SDK and the graphical desktop originally assigned different labels to
# the same five opcodes. Keep the desktop's on-disk binding and recognize
# the SDK dictionary separately for source interchange.
FUSED = {281:(153,"relu_square",1), 282:(154,"square_sqrt",1),
         283:(155,"sum3_relu",3), 284:(156,"dot3_relu",6), 285:(157,"mean_relu",1)}


def sdk_digest():
    data = registry(6)
    data['version'] = 7
    data['commands'].extend(dict(id=i, opcode=o, name=name, inputs=n, outputs=1)
                            for i,(o,name,n) in FUSED.items())
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
