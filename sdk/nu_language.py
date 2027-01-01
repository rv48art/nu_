"""nu_ 1.0.90 — text, glyphs and lossless executable packing."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile
import zlib

import compound_commands as cc
import constants
import directlex
import geometric_commands as geo
import language5 as vm
import nu_glyph
import parameter_codec
import polymorph
from compact import varint, readvar

LIMIT = 1048576
SOURCE_SUFFIXES = frozenset(('.nu', '.nus'))


def source_text(data):
    """Both notations are UTF-8. Historical game saves also use .nus."""
    if data.startswith(b'NUS1'):
        raise ValueError('This is a nu_ game save. Open it in the game.')
    if len(data) > 2*LIMIT:
        raise ValueError('File exceeds the source limit')
    return data.decode('utf-8-sig')


CURVES = {
    'arc:relu-square': 'M8 39 A24 24 0 0 1 56 39 M20 28 H44 V52 H20 Z',
    'arc:square-sqrt': 'M9 29 A23 23 0 1 1 23 53 M17 33 H25 L31 42 L42 21 H51',
    'wave:sum3-relu': 'M5 26 Q18 6 32 26 T59 26 M5 41 Q18 21 32 41 T59 41 M32 7 V17 M27 12 H37',
    'wave:dot3-relu': 'M5 32 Q18 4 32 32 T59 32 M5 32 Q18 60 32 32 T59 32 M32 10 V18 M32 46 V54',
    'ring:mean-relu': 'M32 6 A26 26 0 1 1 31.99 6 M17 25 H47 M17 40 H32 L44 30',
}
CATALOG = polymorph.catalog() + [
    dict(id=i, name=name, family=family, pattern=name)
    for (i, (_, name, _, _)), family in zip(directlex.COMPOUND.items(),
                                           ['curved', 'hybrid', 'curved', 'hybrid', 'radial'])]
NAMES = {r['name']: r['id'] for r in CATALOG}
TOKENS = {**{r['pattern']: r['id'] for r in CATALOG}, **NAMES, **geo.PATTERNS,
          **{chr(0xe000 + i): i for i in NAMES.values()}, 'push': 1}
BY_ID = {r['id']: r['name'] for r in CATALOG}


def glyph(name):
    if name in geo.PATTERNS:
        return geo.glyph(name)
    canonical = BY_ID[TOKENS[name]]
    if canonical not in CURVES:
        return nu_glyph.glyph(NAMES[canonical])
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            f'<path d="{CURVES[canonical]}" fill="none" stroke="black" stroke-width="3.5" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>')


def notation(text, glyphs=True):
    """Convert command tokens only. Comments, labels and literal values stay intact."""
    def command(match):
        word=match.group(2)
        if word not in TOKENS:
            return match.group(0)
        code=TOKENS[word]
        if glyphs:
            value=chr(0xe000+code)
        elif len(word)==1 and ord(word)>=0xe000:
            value='push' if code==1 else BY_ID[code]
        else:
            value=word
        return match.group(1)+value
    return re.sub(r'(?m)^([ \t]*)([^ \t\r\n]+)',command,text)


def arguments(pairs):
    """Parse name=value options without interpreting text as source."""
    result = {}
    for pair in pairs:
        key, sep, raw = pair.partition('=')
        if not sep or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,62}', key):
            raise ValueError('use --arg name=value')
        if key in result:
            raise ValueError('repeated input '+key)
        if raw.startswith('"') or re.fullmatch(r'-?(0|[1-9]\d*)(\.\d+)?([Ee][+-]?\d+)?', raw):
            raw = json.loads(raw)
        result[key] = raw
    return result


def parse(text, inputs=None):
    """Bind optional named constants before pooling, without changing VM opcodes."""
    inputs = {} if inputs is None else dict(inputs)
    seen, name = set(), None
    slots, reserved = {}, set()
    if len(text.encode()) > 2 * LIMIT:
        raise ValueError('source too large')
    labels, pool, indices, rows, jumps = {}, [], {}, [], []
    for line, raw in enumerate(text.splitlines(), 1):
        token = raw.strip()
        if token.startswith('# @slot '):
            decl = re.fullmatch(r'# @slot ([A-Za-z_][A-Za-z0-9_]{0,62}) ([0-9]{1,4})', token)
            if not decl or int(decl[2]) >= 4096:
                raise ValueError(f'line {line} expected # @slot name 0..4095')
            slot = int(decl[2])
            if decl[1] in slots or slot in reserved:
                raise ValueError(f'line {line} slot name or address already declared')
            slots[decl[1]] = slot
            reserved.add(slot)
            continue
        if token.startswith('# @input '):
            match = re.fullmatch(r'# @input ([A-Za-z_][A-Za-z0-9_]{0,62})', token)
            if not match or name is not None or match[1] in seen:
                raise ValueError(f'line {line} invalid or repeated input declaration')
            name = match[1]
            seen.add(name)
            continue
        if not token or token.startswith('#'):
            continue
        if name is not None and TOKENS.get(token.split()[0]) != 1:
            raise ValueError(f'line {line} expected push for {name}')
        if re.fullmatch(r'[A-Za-z_]\w*:', token):
            if token[:-1] in labels:
                raise ValueError(f'line {line} duplicate label')
            labels[token[:-1]] = len(rows)
            continue
        fields = token.split(maxsplit=1)
        op = TOKENS.get(fields[0])
        if op is None or len(fields) != 1 + (op in vm.ARG):
            raise ValueError(f'line {line} unknown instruction or wrong arity')
        row = [op]
        if op in vm.ARG:
            value = fields[1]
            if op == 1:
                try:
                    v = json.loads(value)
                except (ValueError, RecursionError):
                    raise ValueError(f'line {line} expected a number or a double-quoted string after push') from None
                if type(v) not in (str, int, float):
                    raise ValueError(f'line {line} expected scalar')
                if name is not None:
                    supplied = inputs.pop(name,v)
                    if type(supplied) is not type(v):
                        raise ValueError(f'line {line} wrong type for {name}, expected {type(v).__name__}')
                    v, name = supplied, None
                if ((type(v) is float and not math.isfinite(v)) or
                    (type(v) is int and abs(v)>2**63-1) or
                    (type(v) is str and (len(v.encode())>4096 or '\0' in v))):
                    raise ValueError(f'line {line} scalar outside VM limits')
                key = (type(v), repr(v))
                if key not in indices:
                    indices[key] = len(pool)
                    pool.append(v)
                row.append(indices[key])
            elif op in (12, 13, 14):
                jumps.append((line, row, value))
            else:
                if op in (2, 3) and value.startswith('@'):
                    if value[1:] not in slots:
                        raise ValueError(f'line {line} unknown slot {value[:65]}')
                    arg = slots[value[1:]]
                else:
                    try:
                        arg = int(value)
                    except ValueError:
                        raise ValueError(f'line {line} expected a whole-number operand') from None
                if not 0 <= arg <= (4096 if op == 16 else 4095):
                    raise ValueError(f'line {line} invalid operand')
                row.append(arg)
        rows.append(row)
    if name is not None:
        raise ValueError('missing constant for '+name)
    if inputs:
        raise ValueError('unknown input '+str(next(iter(inputs))))
    for line, row, label in jumps:
        if label not in labels or labels[label] >= len(rows):
            raise ValueError(f'line {line} invalid label {label}')
        row.append(labels[label])
    return dict(constants=pool, code=rows)


def compile_text(source, inputs=None):
    return cc.assemble(dict(cc.schema(), **parse(source, inputs)))


def packed(raw):
    offsets = list(directlex.instruction_offsets(raw))
    if not 1 <= len(offsets) <= 65536:
        raise ValueError('instruction count')
    ops = bytes(raw[p] for p in offsets)
    args = [readvar(raw, p+1)[0] for p in offsets if raw[p] in vm.ARG]
    pool = raw[:offsets[0]]
    return (b'NP1' + varint(len(pool)) + pool + varint(len(ops)) + ops +
            parameter_codec.encode(args, [0] * len(args)))


def candidates(raw):
    options = [raw, packed(raw)]
    options = [x for x in options if len(x) <= LIMIT]
    return options + [b'NZ1' + zlib.compress(x, 9) for x in options]


def minimize(raw):
    return min(candidates(raw), key=len)


def optimized(raw):
    """Use the 1.0.89 optimizer, retaining the shorter desktop transport when useful."""
    import executable_parameters
    import program_optimizer
    from shared_parameters import Registry
    best = program_optimizer.optimize(raw, Registry([]))
    vm5 = executable_parameters.decode(best)
    compact = constants.pack(vm5)
    options = [best, *candidates(raw), *candidates(compact)]
    return min(options, key=len)


def unpack(blob):
    if len(blob) > LIMIT:
        raise ValueError('file size')
    if blob.startswith(b'NZ1'):
        stream = zlib.decompressobj()
        blob = stream.decompress(blob[3:], LIMIT + 1)
        if len(blob) > LIMIT or not stream.eof or stream.unused_data:
            raise ValueError('compressed stream')
    if blob.startswith(b'NP1'):
        size, p = readvar(blob, 3)
        head = blob[p:p+size]
        if list(directlex.instruction_offsets(head)):
            raise ValueError('pool')
        n, p = readvar(blob, p+size)
        if not 1 <= n <= 65536 or p+n >= len(blob):
            raise ValueError('instruction count')
        ops = blob[p:p+n]
        count = sum(op in vm.ARG for op in ops)
        args = iter(parameter_codec.decode(blob[p+n:], [0]*count))
        raw = bytearray(head)
        for op in ops:
            raw.append(op)
            if op in vm.ARG:
                raw.extend(varint(next(args)))
        blob = bytes(raw)
    if blob[:3] not in (b'VM5', b'VM6') or len(blob) > LIMIT:
        raise ValueError('bytecode')
    return blob


class Session:
    """Reusable, bounded state for trusted nu_ programs. No host callbacks.

    Events write their scalar fields into slots starting at zero. Other slots
    retain their previous values. The previous frame survives a failed event.
    """
    def __init__(self, blob, *, budget=1000000):
        if type(budget) is not int or not 1 <= budget <= 1000000:
            raise ValueError('event instruction limit must be 1..1000000')
        self._program = vm.prepare(constants.unpack(unpack(blob)))
        self._budget = budget
        self._running = False
        self.reset()

    @staticmethod
    def _copy(state):
        # Arrays can share backing storage. Preserve aliasing within an event
        # while keeping failed writes out of the committed state.
        copies, pending = {}, []
        def item(value):
            if type(value) is not list:
                return value
            key = id(value)
            if key not in copies:
                copies[key] = []
                pending.append(value)
            return copies[key]
        extended = {i:item(x) for i,x in state.items()}
        count = len(extended)
        while pending:
            values = pending.pop()
            count += len(values)+1
            if count > 262144:
                raise ValueError('session state limit')
            copies[id(values)].extend(item(x) for x in values)
        return extended

    def reset(self):
        if self._running:
            raise ValueError('event in progress')
        self._memory = {}
        self.frames = 0

    def event(self, *fields):
        if self._running:
            raise ValueError('nested event')
        if len(fields) > 512:
            raise ValueError('at most 512 input fields')
        for field in fields:
            if ((type(field) is int and abs(field) <= 2**63 - 1) or
                (type(field) is float and math.isfinite(field)) or
                (type(field) is str and '\0' not in field and len(field.encode())<=4096)):
                continue
            raise ValueError('expected a finite number or a short text field')
        self._running = True
        try:
            candidate = self._copy(self._memory)
            candidate.update(enumerate(fields))
            try:
                result = vm.execute_prepared(self._program, self._budget, memory=candidate)
            except (ArithmeticError, KeyError, TypeError, IndexError, ValueError) as err:
                raise ValueError(f'event {self.frames+1} failed · {err}') from None
            self._memory = self._copy(candidate)
            self.frames += 1
            return result
        finally:
            self._running = False


def execute(blob, native=False):
    raw = unpack(blob)
    if not native:
        return vm.run(constants.unpack(raw))
    import os
    exe = Path(__file__).with_name('native.exe' if os.name == 'nt' else 'native').resolve()
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / 'program'
        path.write_bytes(raw)
        if Path(__file__).absolute().parent == Path('/usr/lib/nu-os/sdk'):
            # The installed SDK uses the separate, root-owned Studio worker.
            # Never reroute a failed sandbox start to a direct invocation.
            import sys
            sys.path.insert(0,'/usr/lib/nu-os/studio')
            import worker
            if Path(worker.__file__).resolve()!=Path('/usr/lib/nu-os/studio/worker.py'):
                raise PermissionError('Missing installed worker')
            return worker.run(path)
        cmd = [exe, path]
        proc = subprocess.run(cmd, capture_output=True, timeout=8, stdin=subprocess.DEVNULL)
        if proc.returncode:
            raise ValueError(proc.stderr.decode().strip())
        return proc.stdout.decode().splitlines()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--build', type=Path)
    parser.add_argument('--native', action='store_true')
    parser.add_argument('--arg', action='append', default=[], metavar='NAME=VALUE', help='set a typed source constant')
    args = parser.parse_args()
    try:
        with args.source.open('rb') as f:
            data = f.read(2*LIMIT+1)
        if args.source.suffix.lower() in SOURCE_SUFFIXES:
            data = optimized(compile_text(source_text(data), arguments(args.arg)))
        elif args.arg:
            parser.error('--arg needs a .nu or .nus source file')
        if args.build:
            data = optimized(unpack(data))
            with args.build.open('xb') as f:
                f.write(data)
        else:
            for value in execute(data, args.native):
                print(value)
    except (OSError,ValueError,TypeError,ArithmeticError,RecursionError,KeyError,IndexError,zlib.error) as err:
        parser.error(str(err))
