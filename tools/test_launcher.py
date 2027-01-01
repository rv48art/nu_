"""Negative checks for a locally built Windows QA launcher. No installation or guest startup is expected."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / '.work'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, default=WORK / 'stage')
    ns = parser.parse_args()
    stage = ns.stage.resolve()
    if not stage.is_relative_to(WORK.resolve()):
        parser.error('Choose a local stage under .work')
    tmp = WORK / 'tmp'
    tmp.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix='test-launcher-', dir=tmp) as wd:
        current = Path(wd)
        tool = current / 'Capture QA.exe'
        shutil.copyfile(stage / tool.name, tool)
        runtime = current / 'runtime'
        shutil.copytree(stage / 'runtime', runtime)
        images = current / 'images'
        images.mkdir()
        (images / 'nu_OS_2.0-rc4_Open_amd64.iso').write_bytes(b'wrong image')
        # Never pass a reference to a user VM. In this build all variables and disks live here.
        trace = current / 'test'
        trace.mkdir()
        drive = trace / 'data/Open'
        drive.mkdir(parents=True)
        error = trace / 'launcher-error.txt'

        def check(name, mode, expected):
            error.unlink(missing_ok=True)
            result = subprocess.run([tool, trace, '1', 'Open', mode, 'uefi'],
                                    timeout=25, cwd=current, stdin=subprocess.DEVNULL)
            reason = error.read_text('utf-8-sig') if error.exists() else ''
            if result.returncode != 1 or expected not in reason:
                raise RuntimeError(f'{name} returned {result.returncode} {reason}')
            if (trace / 'launcher-running.png').exists():
                raise RuntimeError('Unexpected machine start')
            print('PASS', name, flush=True)

        check('reject an incorrect ISO', 'Live', 'Image verification failed')
        extra = runtime / 'qemu/unlisted-library.dll'
        extra.write_bytes(b'non-executable fixture')
        check('reject an unlisted library', 'Live', 'Unexpected library')
        extra.unlink()
        extra = runtime / 'qemu/share/extra.cfg'
        extra.write_bytes(b'unknown data')
        check('reject an unlisted configuration', 'Live', 'Unexpected library or other file')
        extra.unlink()
        sub=runtime/'firmware/old'
        sub.mkdir()
        check('reject an unlisted folder', 'Live', 'Unexpected runtime directory')
        sub.rmdir()
        check('require a saved disk to start installed', 'Boot', 'Wrong startup mode')
        check('require a saved disk to recover', 'Recovery', 'Wrong startup mode')
        disk = drive / 'Machine.qcow2'
        record = drive / 'firmware.txt'
        original = b'fixture'
        disk.write_bytes(original)
        check('require a firmware record', 'Boot', 'firmware record')
        record.write_text('broken')
        check('reject an unknown firmware type', 'Boot', 'Unknown firmware')
        record.write_text('UEFI')
        check('preserve an existing disk on install', 'Install', 'Wrong startup mode')
        if disk.read_bytes() != original:
            raise RuntimeError('Disk was changed')
        disk.unlink()
        # The data, disk chain, emulator and firmware settings all live under the test directory.
        img = runtime/'qemu/qemu-img.exe'
        def create(name, size, *extra):
            subprocess.run([img,'create','-q','-f','qcow2',*extra,name,size],
                           cwd=drive,stdin=subprocess.DEVNULL,check=True,timeout=25)
        create(disk,'2G')
        check('reject a wrong-capacity disk','Boot','standalone nu_ OS 48 GiB')
        disk.unlink()
        backing=drive/'base.qcow2'
        create(backing,'48G')
        initial=backing.read_bytes()
        create(disk,'48G','-F','qcow2','-b',backing)
        check('reject a dependent disk','Boot','standalone nu_ OS 48 GiB')
        if backing.read_bytes()!=initial:raise RuntimeError('Base disk changed')
        disk.unlink()
        backing.rename(disk)
        saved=drive/'UEFI.fd'
        saved.write_bytes(b'wrong size')
        check('reject truncated guest firmware variables','Boot','Unexpected UEFI settings size')
        if disk.read_bytes()!=initial:raise RuntimeError('Standalone disk changed')
        disk.unlink()
        fd = runtime / 'firmware/OVMF_CODE_4M.fd'
        fd.write_bytes(b'changed firmware')
        check('reject modified firmware', 'Live', 'File check failed')
        print('13 launcher checks passed')


if __name__ == '__main__':
    main()
