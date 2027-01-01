# SPDX-License-Identifier: GPL-3.0-or-later
"""nu_ for Portal Linux. Uses the same 84-symbol compiler as the desktop."""
from pathlib import Path
import sys
import argparse
sys.path.insert(0,'/usr/lib/nu')
import nu_language as nu

def main():
    parser=argparse.ArgumentParser(description=__doc__,prog='nu_')
    parser.add_argument('source',type=Path)
    parser.add_argument('--build',type=Path)
    parser.add_argument('--native',action='store_true')
    parser.add_argument('--symbols',action='store_true')
    parser.add_argument('--words',action='store_true')
    parser.add_argument('--arg',action='append',default=[],metavar='NAME=VALUE')
    a=parser.parse_args()
    if not a.source.is_file():parser.error('Select a file')
    with a.source.open('rb') as f:data=f.read(2*nu.LIMIT+1)
    if a.source.suffix in ('.nu','.nus'):
        source=data.decode('utf-8-sig')
        data=nu.compile_text(source,nu.arguments(a.arg))
        if a.symbols or a.words:
            print(nu.notation(source,a.symbols),end='')
            return
    elif a.arg or a.words or a.symbols:parser.error('Choose .nu or .nus source.')
    if a.build:
        with a.build.open('xb') as f:f.write(nu.optimized(nu.unpack(data)))
    else:
        for output in nu.execute(data,a.native):print(output)
if __name__=='__main__':
    try:main()
    except Exception as e:
        print(str(e)[:360],file=sys.stderr)
        sys.exit(1)
