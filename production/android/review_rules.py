# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline review of nu_ Guard 0.3.11 decisions, without running any APK.

Use a separately verified copy of the complete Source folder. The optional
Java check compiles the Guard interpreter from that source with a trusted
local JDK. The APK read here provides data only. It is never extracted.
"""
import argparse
import base64
import collections
import datetime
import hashlib
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(PROJECT/'sdk'))
import nu_language as vm

APK = 'a92132f0454a9f19fb528ba2058b44efbf1b26e08bacc6bcda406547ff238c17'
APK_BYTES = 197111798
SHARED = ('Engine', 'Excerpt', 'NextCheck', 'Protection', 'ScanPower', 'Vpn', 'WebScope')
PRODUCT = ('Database', 'FactoryName', 'FileIntegrity', 'PackageScope', 'Release')
NAME = 'assets/policies/'
TOKENS = 'assets/tokens.txt'
RULES = {k: 'shared/policies/'+k+'.nu' for k in SHARED}
RULES.update({k: 'android-system/guard/'+k+'.nu' for k in PRODUCT})
COUNTS = dict(Protection=32, Engine=288, NextCheck=600, WebScope=64, Excerpt=40,
              Database=16, FactoryName=4, FileIntegrity=16, PackageScope=16,
              Release=16, ScanPower=160, Vpn=16)
JAVA = ('mobile/src/art/nu/home/Nu.java', 'guard/runtime/Machine.java',
        'production/android/GuardRuleCheck.java')
GENERATOR = 'shared/tools/test_rules.py'


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source(name):
    p = PROJECT/name
    need(p.is_relative_to(PROJECT) and p.resolve(strict=True) == p and p.is_file(),
         'Expected the reviewed project path '+name)
    need(0 < p.stat().st_size <= 1024**2, 'Source size '+name)
    return p.read_bytes()


def resources():
    refs = {NAME+key+'.nu': source(value) for key,value in RULES.items()}
    refs[TOKENS] = source('mobile/assets/tokens.txt')
    return refs


def compare_resources(archive, refs):
    names = archive.namelist()
    need(len(names) == len(set(names)) and len(names) <= 8192, 'Duplicate or excessive APK entries')
    relevant = {name for name in names if name.startswith(NAME) or name == TOKENS}
    need(relevant == set(refs), 'Unexpected or missing packaged policy')
    for name in sorted(relevant):
        record = archive.getinfo(name)
        need(not record.is_dir() and not record.flag_bits & 1 and
             record.file_size == len(refs[name]) <= 65536, 'Policy size '+name)
        with archive.open(record) as item:
            need(item.read(record.file_size + 1) == refs[name], 'Policy contents '+name)


def compare_apk(path, refs):
    need(path.resolve(strict=True) == path and path.is_file() and path.stat().st_size == APK_BYTES,
         'Choose the released nu_ Guard 0.3.11 APK')
    with path.open('rb') as raw:
        before = os.fstat(raw.fileno())
        need(hashlib.file_digest(raw, 'sha256').hexdigest() == APK, 'Unexpected APK')
        raw.seek(0)
        with zipfile.ZipFile(raw) as z:
            compare_resources(z, refs)
        after = path.stat()
        need(os.path.samestat(before, after) and before.st_mtime_ns == after.st_mtime_ns and
             before.st_size == after.st_size, 'Package changed during the check')


def decisions():
    common = runpy.run_path(str(PROJECT/GENERATOR))
    for label, inputs, outcome in common['cases']():
        if label in SHARED:
            yield label, inputs, outcome
    bits = (0, 1)
    for a,b,c,d in itertools.product(bits, repeat=4):
        yield 'Database', dict(exclusive=a, cld=b, large=c, medium=d), (
            0 if not a else 4 if b else 3 if c else 2 if d else 1)
        yield 'FileIntegrity', dict(readable=a, exact_size=b, full_read=c, exact_hash=d), (
            0 if not a else 2 if not b else 0 if not c else 1 if d else 2)
        yield 'Release', dict(known=a, behind=b, live=c, same=d), (
            0 if not a else 1 if b else 4 if not c else 2 if d else 3)
        yield 'PackageScope', dict(self_app=a, system=b, included=c, updated=d), (
            int(not a and (not b or c or d)))
        yield 'Vpn', dict(observed=a, network=b, vpn=c, validated=d), (
            0 if not a else 1 if not b else 2 if not c else 4 if d else 3)
    for split,app_set in itertools.product(bits, repeat=2):
        yield 'FactoryName', dict(split=split, app_set=app_set), 1+app_set if split else 0
    for plugged,charging in itertools.product(bits, repeat=2):
        for pct,temp in itertools.product((-1,0,1,24,25,26,99,100), (0,300,399,400,410)):
            yield 'ScanPower', dict(plugged=plugged, charging=charging, percent=pct, temperature=temp), (
                0 if not (plugged and charging) else 2 if pct < 25 else 3 if temp >= 400 else 1)


def exercise(refs):
    source_text = {key: vm.source_text(refs[NAME+key+'.nu']) for key in RULES}
    symbols = {k: vm.notation(v) for k,v in source_text.items()}
    counts = collections.Counter()
    recorded = set()
    lines = []
    for key, inputs, expected in decisions():
        ident = (key, tuple(sorted(inputs.items())))
        need(ident not in recorded, 'Repeated input group')
        recorded.add(ident)
        raw = vm.compile_text(source_text[key], inputs)
        need(raw == vm.compile_text(symbols[key], inputs), 'Notation mismatch '+key)
        need(vm.execute(raw) == [expected] and vm.execute(vm.optimized(raw)) == [expected],
             'Review nu_ result '+key+' '+str(inputs))
        counts[key] += 1
        values = ','.join(k+'='+str(n) for k,n in inputs.items())
        lines.append('\t'.join((key, values, base64.b64encode(raw).decode('ascii'), str(expected))))
    need(counts == COUNTS, 'Wrong decision counts')
    return ('\n'.join(lines)+'\n').encode('ascii')


def separate(path):
    if PROJECT.name == 'Source' and PROJECT.parent.name == '2.1-rc4':
        return not path.is_relative_to(PROJECT.parent)
    return not path.is_relative_to(PROJECT) or path.is_relative_to(PROJECT/'.work')


def java_check(jdk, refs, data):
    root = jdk.resolve(strict=True)/'bin'
    need(separate(Path(tempfile.gettempdir()).resolve(strict=True)), 'Use temporary space outside the release')
    with tempfile.TemporaryDirectory(prefix='nu-rule-review-') as name:
        work = Path(name).resolve(strict=True)
        need(separate(work), 'Use a separate temporary directory')
        for key in RULES:
            (work/(key+'.nu')).write_bytes(refs[NAME+key+'.nu'])
        (work/'tokens.txt').write_bytes(refs[TOKENS])
        (work/'cases.tsv').write_bytes(data)
        for rel in JAVA:
            (work/Path(rel).name).write_bytes(source(rel))
        env = {k:v for k,v in os.environ.items()
               if k.upper() in ('SYSTEMROOT','WINDIR','LANG','LC_ALL','PATH','PATHEXT')}
        env.update(HOME=name, TEMP=name, TMP=name, TMPDIR=name, USERPROFILE=name)

        def run(tool, *args):
            exe = root/(tool+('.exe' if os.name == 'nt' else ''))
            need(exe.is_file(), 'Use a JDK with a Java compiler')
            result = subprocess.run([exe, *args], cwd=work, env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf8', errors='replace',
                timeout=200, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            need(result.returncode == 0, 'Java policy review failed '+result.stderr[-1100:])
            return result.stdout.strip()

        run('javac','-J-Xmx192m','-J-XX:ActiveProcessorCount=2','--release','8','-proc:none',
            '-encoding','UTF-8','-d','.',*(Path(rel).name for rel in JAVA))
        value = run('java','-Xmx192m','-XX:ActiveProcessorCount=2','-cp','.', 'GuardRuleCheck')
        need(value == 'PASS '+str(sum(COUNTS.values()))+' '+str(len(COUNTS)), 'Incomplete Java check')
        return value


def review(apk=None, jdk=None):
    files = [*RULES.values(), 'mobile/assets/tokens.txt', 'sdk/nu_language.py',
             'production/android/review_rules.py', GENERATOR, *JAVA]
    original = {k:sha(source(k)) for k in files}
    refs = resources()
    if apk is not None:
        compare_apk(apk.absolute(), refs)
    rows = exercise(refs)
    result = java_check(jdk, refs, rows) if jdk else None
    need(all(sha(source(k)) == v for k,v in original.items()), 'Source changed during review')
    return dict(checked=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
        inputs=original, apk=APK if apk else None,
        packaged={k:sha(data) for k,data in refs.items()} if apk else None,
        vectors=sha(rows), rules=COUNTS, cases=sum(COUNTS.values()), java=result,
        comparisons=['word and symbol bytecode','desktop output','optimized desktop output'] +
                    (['Java compiler and interpreter built from Guard sources'] if jdk else []),
        scope='Offline policy checks. These do not contact a device, run the APK, test a VPN route or establish scan coverage.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apk', type=Path, help='Verified Guard 0.3.11 update')
    parser.add_argument('--jdk', type=Path, help='Trusted JDK 17 home for the interpreter comparison')
    parser.add_argument('--receipt', type=Path, help='Non-existing JSON file outside Source')
    config = parser.parse_args()
    saved = review(config.apk, config.jdk)  # Reads only release inputs.
    if config.receipt:
        dest = config.receipt.absolute()
        need(dest.resolve() == dest and separate(dest)
             and dest.suffix == '.json' and dest.parent.is_dir(), 'Use a new receipt path outside Source')
        data = (json.dumps(saved, sort_keys=True, indent=2)+'\n').encode()
        with dest.open('xb') as f:
            need(f.write(data) == len(data), 'Incomplete write')
        need(dest.read_bytes() == data, 'Check receipt')
        print('Receipt SHA-256',sha(data))
    print('PASS', len(COUNTS), 'rules,',saved['cases'],'cases',
          'APK matched' if config.apk else 'source only',
          'JVM matched' if config.jdk else 'desktop only')


if __name__ == '__main__':
    main()
