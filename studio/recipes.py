"""Read-only interface between the desktop and its own nu_ source programs."""
import argparse
import functools
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SYSTEM = HERE / 'System'
sys.path.insert(0,str(HERE.parent/'sdk'))
import nu_language as nu

# Only these installed programs are used by the desktop and image builder.
PROGRAMS = {
    'Build': ('Choose editions, resources and build steps', 'call'),
    'Edition': ('Select firmware, kernel and package sources', 'text_equal'),
    'Boot': ('Generate GRUB or BIOS menu entries', 'jump'),
    'Firewall': ('Generate the dual-stack firewall rules', 'array'),
    'Kernel': ('Configure kernel and network settings', 'store'),
    'Privacy': ('Generate sudo, package verification and core file policies', 'text_equal'),
    'Guard': ('Prioritise the security checks for this session', 'jz'),
    'Services': ('Choose which services start automatically', 'index'),
    'Workspace': ('Compose the desktop for live or installed use', 'load'),
    'Health': ('Prioritise system status messages', 'jz'),
    'Audit': ('Check image reports before packaging', 'ge'),
    'Antivirus': ('Generate scanner policies or explain protection', 'text_equal'),
    'Weave': ('Calculate the wallpaper curves', 'sin')
}


def source(name):
    if name not in PROGRAMS:
        raise ValueError('Unknown OS program')
    return (SYSTEM/(name+'.nu')).read_text('utf8')


def run(name, **inputs):
    # The reference VM has no system calls. A program can only return values.
    return nu.execute(nu.compile_text(source(name), inputs))


def workspace(live):
    sections = {}
    for value in run('Workspace',live=int(live)):
        if value.startswith('[') and value.endswith(']'):
            key=value[1:-1]
            if key in sections:
                raise ValueError('Duplicate desktop group')
            sections[key]=[]
        else:
            sections[key].append(value)
    if len(sections['session'])!=3 or not sections['dock']:
        raise ValueError('Invalid desktop groups')
    return sections


def advice(live, info):
    if 'Host build' in info:
        return 'This workspace uses Windows. Open Guard to check Microsoft Defender or review Windows Security.'
    return run('Health',live=int(live),firewall=info['Firewall service'],
               apparmor=info['AppArmor'],updates=info['Update timer'],secure=info['Secure Boot'])[0]


def weave(execute=run):
    # One value for opacity and 121 pairs of coordinates per curve.
    bands=[]
    for first in range(0,168,12):
        packet=execute('Weave',first=first,count=12)
        if len(packet)!=12*243:
            raise ValueError('Wallpaper geometry incomplete')
        bands.extend([packet[i:i+243] for i in range(0,len(packet),243)])
    return {'program':hashlib.sha256(source('Weave').encode()).hexdigest(),'bands':bands}


@functools.lru_cache(maxsize=1)
def curves():
    # The image build caches the nu_ output to keep session startup fast.
    path=HERE/'curves.json'
    if path.is_file():
        data=json.loads(path.read_text())
        if data['program']==hashlib.sha256(source('Weave').encode()).hexdigest():
            return data['bands']
    return weave()['bands']


def main():
    parser=argparse.ArgumentParser(prog='nu_ system',description='Run the installed OS programs in preview mode. No system changes.')
    parser.add_argument('program',choices=sorted(PROGRAMS),nargs='?')
    parser.add_argument('--arg',action='append',default=[],metavar='NAME=VALUE')
    parser.add_argument('--source',action='store_true',help='show the exact source')
    opts=parser.parse_args()
    if not opts.program:
        print('nu_ OS   /   System source\n')
        for name,(description,_) in PROGRAMS.items():
            print(f'  {name:<12} {description}')
        print('\nTry  nu_ system Build --arg edition=Open')
        print('View nu_ system Boot --source')
        print('Preview only. No configuration or disk changes.')
        return
    if opts.source:
        print(source(opts.program),end='')
        return
    try:
        # Same isolated native execution as nu_ run. The build adapter lives on
        # the development host and is never called through this preview.
        values=nu.execute(nu.optimized(nu.compile_text(source(opts.program),nu.arguments(opts.arg))),True)
    except (OSError,ValueError,TypeError,ArithmeticError,RecursionError) as err:
        parser.error(str(err))
    for value in values:
        print(value)


if __name__=='__main__':
    main()
