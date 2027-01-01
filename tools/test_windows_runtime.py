"""Offline checks for the MSYS2 inventory and signed release inputs on Windows.

Usage after bootstrap: python -ISB tools/test_windows_runtime.py
The only edits are to private fixtures created in .work/tmp.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import msys_runtime as rt


class WindowsRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record=json.loads(rt.LOCK.read_text('utf8'))
        cls.source=rt.WORK/'windows-runtime'
        cls.runtime=rt.WORK/'tools/qemu'
        cls.pins=cls.record['packages']

    def scratch(self):
        tmp=tempfile.TemporaryDirectory(dir=rt.WORK/'tmp')
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def test_inventory(self):
        self.assertEqual(len(self.pins),93)
        self.assertEqual(len(self.record['files']),385)
        self.assertEqual(rt.check(self.runtime,self.record),385)
        names=[f for pkg in self.pins.values() for aliases in pkg['members'].values() for f in aliases]
        self.assertEqual(len(set(n.lower() for n in names)),len(names))
        self.assertEqual(sorted(names),sorted(self.record['files']))
        expected=set(p['source'] for p in self.pins.values()) | set(self.record['native_sources'])
        self.assertEqual(expected,set(self.record['sources']))
        self.assertEqual(len(expected),99)

    def test_local_paths(self):
        folder=self.scratch()
        self.assertEqual(rt.validate(folder,'share/bios.bin'),folder/'share/bios.bin')
        for bad in ('..','../outside','a/../b','/absolute','f:alt','name.','name ','folder//file',
                    'folder\\file','C:/drive','x/NUL.txt','aux','COM1.dll','PRN','.', ''):
            with self.subTest(path=bad), self.assertRaises(ValueError):
                rt.validate(folder,bad)

    def test_unlisted_and_changed(self):
        path=self.scratch()
        f=path/'test.txt'
        f.write_bytes(b'original')
        record={'files':{'test.txt':rt.digest(f)}}
        self.assertEqual(rt.check(path,record),1)
        folder=path/'empty'
        folder.mkdir()
        with self.assertRaises(ValueError):rt.check(path,record)
        folder.rmdir()
        more=path/'another.txt'
        more.write_bytes(b'second')
        with self.assertRaises(ValueError):rt.check(path,record)
        more.unlink()
        f.write_bytes(b'updated')
        with self.assertRaises(ValueError):rt.check(path,record)
        f.unlink()
        with self.assertRaises(ValueError):rt.check(path,record)

    def test_recorded_signature(self):
        folder=self.scratch()
        name=min(self.pins,key=lambda k:self.pins[k]['size'])
        for leaf in ('keys.gpg',name,name+'.sig'):
            shutil.copyfile(self.source/leaf,folder/leaf)
        file=folder/name
        self.assertEqual(rt.digest(file),self.pins[name]['sha256'])
        rt.signature(folder,file)
        with file.open('ab') as stream:stream.write(b'changed')
        with self.assertRaises(subprocess.CalledProcessError):rt.signature(folder,file)

    def test_trust_inputs(self):
        path=self.scratch()
        key=path/'keys.gpg'
        key.write_bytes(b'different keyring')
        with self.assertRaisesRegex(ValueError,'keyring'):rt.inputs(path,self.record)
        shutil.copyfile(self.source/'keys.gpg',key)
        (path/'ucrt64.files').write_bytes(b'different index')
        with self.assertRaisesRegex(ValueError,'index'):rt.inputs(path,self.record)

    def test_emulator(self):
        binary=self.runtime/'qemu-system-x86_64.exe'
        rt.check(self.runtime,self.record)
        for args,required in [(('--version',),('version 11.2.0',)),(('-accel','help'),('whpx','tcg')),
                              (('-display','help'),('sdl',)),(('-audiodev','help'),('dsound',))]:
            data=subprocess.run([binary,*args],cwd=self.runtime,stdin=subprocess.DEVNULL,
                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True,timeout=25)
            output=data.stdout.decode('utf8','replace')
            for name in required:self.assertIn(name,output)

if __name__=='__main__':unittest.main(verbosity=2)
