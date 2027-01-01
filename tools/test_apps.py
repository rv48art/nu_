# SPDX-License-Identifier: GPL-3.0-or-later
"""Standalone app exports. Optional real Android build with NU_CHECK_APK=1."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import apphost as app
from apphost import nu_file,nu_read

class AppTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.square=app.ROOT/'sdk/examples/Square.nu'
        self.package=self.root/'Square.nuapp'
        nu_file.pack(self.square,self.package)

    def test_program_inputs(self):
        default=app.program(self.square,{})
        self.assertEqual(default,app.program(self.package,{}))
        bound=app.program(self.package,app.nu.arguments(['side=16']))
        self.assertNotEqual(default,bound)
        number=self.root/'number.txt'
        number.write_bytes(b'16')
        data=self.root/'Number.nufile'
        nu_file.pack(number,data)
        message=self.root/'Message.nu'
        message.write_bytes(b'# @input text\npush ""\nprint\nhalt\n')
        for p in (number,data):
            text=nu_read.bind(['text='+str(p)],{})
            self.assertEqual({'text':'16'},text)
            self.assertEqual(app.program(message,{'text':'16'}),app.program(message,text))
            with self.assertRaises(ValueError):
                app.program(self.package,nu_read.bind(['side='+str(p)],{}))
        with self.assertRaises(ValueError):
            nu_read.bind(['side='+str(data)],{'side':'4'})

    def test_wrong_inputs(self):
        source=self.root/'Foreign.exe'
        source.write_bytes(b'opaque test bytes')
        packed=self.root/'Original.nuapp'
        nu_file.pack(source,packed)
        other=self.root/'Unit.nu'
        other.write_bytes(b'# @unit 1 gd lf exact\n')
        for p in (source,packed,other):
            with self.assertRaises(ValueError):app.program(p,{})
        broken=bytearray(self.package.read_bytes())
        broken[-1]^=1
        self.package.write_bytes(broken)
        with self.assertRaises(ValueError):app.program(self.package,{})

    def test_new_only(self):
        dest=self.root/'Square.exe'
        dest.write_bytes(b'saved')
        with self.assertRaises(ValueError):app.build(self.square,dest)
        with self.assertRaises(FileExistsError):app.publish(self.square,dest)
        self.assertEqual(dest.read_bytes(),b'saved')
        with self.assertRaises(ValueError):app.build(self.square,self.root/'wrong.bin')
        with self.assertRaises(ValueError):app.build(self.square,self.root/'wrong.exe',test=True)
        for bad in ('..','a/b','a<>','a"b','á'*53):
            with self.assertRaises(ValueError):app.label(bad)

    def test_signing_controls(self):
        output=self.root/'Test.apk'
        for appid in ('android.phone.test','art.nu.home','com.android.test','xyz','test.x..z','com.Game.test'):
            with self.assertRaises(ValueError):app.build(self.square,output,identifier=appid,version=1,test=True)
        for options in (dict(version=0,test=True),dict(version=1,test=False),dict(version=1,test=True,keystore='x'),dict(version=1,alias='!',test=True)):
            with self.assertRaises(ValueError):app.build(self.square,output,identifier='local.nuapp.square',**options)
        self.assertFalse(output.exists())

    @unittest.skipUnless(os.name=='nt','Windows build')
    def test_windows(self):
        for side in (12,16):
            path=self.root/('S%d.exe'%side)
            values={'side':side}
            result=app.build(self.package,path,title='Square testing',values=values)
            self.assertEqual(app.digest(path),result['sha256'])
            self.assertEqual(hashlib.sha256(app.program(self.square,values)).hexdigest(),result['program'])
            res=subprocess.run([path,'--stdout'],check=True,capture_output=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(res.stdout.strip(),str(side*side).encode())

    @unittest.skipUnless(os.name=='nt','Windows host')
    def test_wrong_template(self):
        with patch.object(app,'HOST_HASH','0'*64):
            dest=self.root/'Bad.exe'
            with self.assertRaises(ValueError):app.build(self.square,dest)
            self.assertFalse(dest.exists())

    @unittest.skipUnless(os.environ.get('NU_CHECK_APK')=='1','Opt in with a local Android SDK and JDK')
    def test_apk(self):
        path=self.root/'Square.apk'
        result=app.build(self.package,path,identifier='local.nuapp.square',version=1,test=True,
                         jdk=os.environ['JAVA_HOME'],android_sdk=os.environ['ANDROID_HOME'])
        self.assertEqual(result['sha256'],app.digest(path))
        with zipfile.ZipFile(path) as a:
            self.assertEqual(app.program(self.package,{}),a.read('assets/program.nub'))
            self.assertIn('classes.dex',a.namelist())
            self.assertIsNone(a.testzip())
            self.assertFalse(any(x.endswith(('.p12','.jks','.key')) for x in a.namelist()))

if __name__=='__main__':unittest.main()
