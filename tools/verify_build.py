"""Recheck both distributed ISOs and rebuild the Windows kit from an empty workspace.

Run from a private development copy of source. Use a reviewed release and a
trusted manifest digest. This does not rebuild guest filesystems or install
anything on the host. The full OS build command is documented in BUILD.md.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import msys_runtime
import verify_tool_sources
from rebuild import WORK, digest, execute, inspect_image, plan, recipes


def require(result, description):
    if not result:
        raise ValueError(description)


def log(message):
    print('PASS ', message, flush=True)


def tool(name, *args):
    subprocess.run([sys.executable, '-ISB', '-u', ROOT / 'tools' / (name + '.py'), *args],
                   cwd=ROOT, check=True)


def source_archives(kit, catalog):
    for component in ('main', 'non-free-firmware'):
        expected = {}
        for record in catalog:
            if record['component'] != component:
                continue
            for part in record['files']:
                key = record['source'] + '/' + part['file']
                if key in expected:
                    require(expected[key]['sha256'] == part['sha256'], key)
                expected[key] = part
        archive = kit / 'debian-sources' / ('debian-' + component + '.zip')
        with zipfile.ZipFile(archive) as z:
            require(len(z.infolist()) == len(expected) and set(z.namelist()) == set(expected), component)
            for name, part in expected.items():
                require(z.getinfo(name).file_size == part['size'], name)
                with z.open(name) as stream:
                    require(hashlib.file_digest(stream, 'sha256').hexdigest() == part['sha256'], name)
        log(f'{len(expected)} {component} files match the re-indexed Debian source records')


def confirm_runtime(kit, stage):
    def hashes(path):
        return {p.relative_to(path).as_posix():digest(p) for p in path.rglob('*') if p.is_file()}
    files = hashes(stage / 'runtime')
    require(files == hashes(kit / 'runtime'), 'The extracted runtime differs from the release')
    log(f'All {len(files)} Windows runtime files match the independent extraction')
    require(not (stage / 'Capture QA.exe').exists(), 'Unexpected private capture launcher')
    tool('test_production')
    log('Freshly compiled Windows launcher verified both editions and the runtime')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit', type=Path, help='root of the separately verified release')
    kit = parser.parse_args().kit.resolve(strict=True)
    require(os.name == 'nt', 'This offline reconstruction uses the Windows toolchain')
    require(kit != ROOT and not ROOT.is_relative_to(kit), 'Use a separate source copy')
    require(not WORK.exists(), 'This test requires an empty development copy')
    r = kit / 'reports'
    data = json.loads((r / 'build.json').read_text('utf8'))
    require(digest(kit / 'Start nu_ OS.exe') == data['launcher_sha256'], 'Release launcher')
    for file, value in data['launcher_sources'].items():
        require(digest(ROOT / 'launcher' / file) == value, file)
    log('Released Windows launcher and final launcher sources match the recorded hashes')
    check = plan(**data['inputs'])
    require(all(data[k] == v for k, v in check.items()), 'Unexpected build plan')
    require(digest(recipes.SYSTEM / 'Build.nu') == data['plan_sha256'], 'Build.nu')
    require([e['step'] for e in data['executions'] if e['status'] == 'passed'] == check['steps'], 'Steps')
    log('Build.nu reproduced the recorded nine-step build')
    tmp = WORK / 'tmp'
    tmp.mkdir(parents=True)
    os.environ.update(TEMP=str(tmp), TMP=str(tmp))
    tool('bootstrap', '--inputs', kit / 'build-inputs')
    msys_runtime.verify_sources(kit / 'windows-sources')
    verify_tool_sources.verify(kit / 'windows-sources/bootstrap', kit / 'build-inputs')
    for ed in ('Open', 'Hardware'):
        reports = r / ed
        dest = WORK / 'iso' / ed
        shutil.copytree(reports, dest / 'reports')
        for f in (kit / 'images').glob('*_' + ed + '_amd64.iso*'):
            shutil.copyfile(f, dest / f.name)
        audit = inspect_image(ed)
        require(audit == data['images'][ed] == json.loads((reports / 'audit.json').read_text('utf8')), ed)
        trace = json.loads((reports / 'nu-trace.json').read_text('utf8'))
        for case in trace:
            name = Path(case['program']).stem
            require(name in recipes.PROGRAMS, name)
            result = execute(name, **case['inputs'])
            require(len(result) == case['outputs'], name)
        log(f"{ed} audit, compiled settings and {len(trace)} output counts matched")
    tool('sources')
    catalog = json.loads((WORK / 'sources.json').read_text('utf8'))
    require(catalog == json.loads((r / 'sources.json').read_text('utf8')), 'Debian mapping')
    log(f'Recovered {len(catalog)} Debian source versions from the supplied inputs')
    source_archives(kit, catalog)
    tool('package_vm')
    confirm_runtime(kit, WORK / 'stage')
    log('Offline host reconstruction complete using the supplied images')


if __name__ == '__main__':
    main()
