"""nu_ OS SDK entry point for trusted local programs."""
import argparse
import json
from pathlib import Path

import binding
import compound_commands
import constants
import language5
from haru_integration import protected_vault

__version__ = '1.0.89'
__all__ = ['assemble', 'protected_vault', 'run']
DEMO = Path(__file__).with_name('compound_demo.json')


def assemble(program, *, legacy=False):
    """Compile the short JSON format using a pinned SDK dictionary."""
    if not isinstance(program, dict) or set(program) != {'constants', 'code'}:
        raise ValueError('expected only constants and code')
    schema = compound_commands.schema(1 if legacy else 2)
    return compound_commands.assemble(dict(schema, **program))


def run(program, *, legacy=False):
    return language5.run(constants.unpack(assemble(program, legacy=legacy)))


def read_source(path):
    with path.open('rb') as f:
        raw = f.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError('source exceeds 2 MiB')
    return json.loads(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__, prog='nu_os.py')
    parser.add_argument('--version', action='version', version=f'nu_ OS {__version__}')
    subs = parser.add_subparsers(dest='action', required=True)
    subs.add_parser('demo', help='compare all five compounds with their original expansions')
    for action, help_text in [('run', 'execute trusted JSON in the Python VM'),
                              ('build', 'assemble JSON into a registry-bound HDD3 executable')]:
        cmd = subs.add_parser(action, help=help_text)
        cmd.add_argument('source', type=Path)
        if action == 'build':
            cmd.add_argument('destination', type=Path)
        cmd.add_argument('--legacy', action='store_true', help='target SDK 1.0.80')
    args = parser.parse_args()
    try:
        if args.action == 'demo':
            program = read_source(DEMO)
            current = assemble(program)
            reference = assemble(program, legacy=True)
            result = language5.run(constants.unpack(current))
            if result != language5.run(constants.unpack(reference)) or result != [16, 3, 4, 0, 1]:
                raise ValueError('demo output mismatch')
            print(f'nu_ OS {__version__}    |    Compound instructions')
            for name, value in zip(compound_commands.COMPOUNDS, result):
                print(f'  {name:20s} {value:8g}')
            print(f'Complete VM program    {len(reference)} -> {len(current)} bytes')
        elif args.action == 'run':
            for value in run(read_source(args.source), legacy=args.legacy):
                print(value)
        else:
            raw = assemble(read_source(args.source), legacy=args.legacy)
            blob = binding.pack(raw)
            with args.destination.open('xb') as f:
                f.write(blob)
            print(f'{args.destination}    {len(raw)} VM bytes    {len(blob)} container bytes')
    except (OSError, ValueError, TypeError, IndexError, KeyError, ArithmeticError, RecursionError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
