"""Synthetic fixtures for the read-only post-login Pi checklist. No hardware needed."""
from pathlib import Path
import contextlib
import io
import json
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import check_board as status


def inputs():
    return dict(board=4,arch='aarch64',bits=64,page=4096,root=(14396,5421),power='throttled=0x0',
                clock='yes',failed='',desktop='2.1~rc4-1',
                files=json.dumps({'nu-os-desktop':True,'nu-auku-data':True,'Installed SHA-256 files':True}),
                guard=json.dumps(dict(ok=True,running=True,engine=True,installed='1.4.7',daily=28226,
                    active_database=28226,current=True,automatic=True,engine_timer=True,engine_current=True,
                    system_updates=True,definitions_timer=True)))


def failed(sample):
    return {entry['check']for entry in status.evaluate(sample)if not entry['ok']}


class Checks(unittest.TestCase):
    def test_device_trees(self):
        for n,soc in ((4,2711),(5,2712)):
            model=f'Raspberry Pi {n} Model B Rev 1.0\0'.encode()
            compat=f'raspberrypi,{n}-model-b\0brcm,bcm{soc}\0'.encode()
            self.assertEqual(status.board_number(model,compat),n)
            self.assertEqual(status.board_number(b'',compat),n)
            self.assertIsNone(status.board_number(model,compat.split(b'\0')[0]))
            self.assertIsNone(status.board_number(b'Raspberry Pi 400 Rev 1.0',compat))
            self.assertIsNone(status.board_number(model.replace(str(n).encode(),str(9-n).encode()),compat))
        self.assertIsNone(status.board_number(b'',b'qemu,virt\0'))
        self.assertIsNone(status.board_number(b'',b'raspberrypi,5-model-b\0brcm,bcm2712\0raspberrypi,4-model-b\0brcm,bcm2711\0'))

    def test_defaults(self):
        for model,size in [(4,4096),(5,16384)]:
            data=dict(inputs(),board=model,page=size)
            self.assertEqual(len(status.evaluate(data)),17)
            self.assertFalse(failed(data))
            self.assertEqual(failed(dict(data,page=8192)),{'Page size'})
            self.assertEqual(failed(dict(data,bits=32)),{'Board and architecture'})
            self.assertEqual(failed(dict(data,arch='x86_64')),{'Board and architecture'})

    def test_power(self):
        self.assertTrue(status.power('throttled=0x0000')[0])
        for offset in (0,16):
            for i,label in enumerate(status.POWER):
                ok,msg=status.power('throttled='+hex(1<<(i+offset)))
                self.assertFalse(ok)
                self.assertIn(label,msg)
                self.assertIn('since boot' if offset else 'now',msg)
        for text in ('','0','throttled=0x0 ok','throttled=0x10000000'):
            self.assertFalse(status.power(text)[0])

    def test_stale_guard(self):
        data=inputs()
        keys='ok running engine current automatic engine_timer engine_current system_updates definitions_timer'.split()
        for k in keys:
            for v in (False,0,1,'true',None):
                state=json.loads(data['guard'])
                state[k]=v
                self.assertTrue(failed(dict(data,guard=json.dumps(state))))
        for k,v in [('daily',28227),('active_database',28224),('installed','1.4.6'),('installed','1.4.7-old')]:
            state=json.loads(data['guard'])
            state[k]=v
            self.assertTrue(failed(dict(data,guard=json.dumps(state))))
        state=json.loads(data['guard'])
        state.update(daily=28227,active_database=28227,installed='1.4.8')
        self.assertFalse(failed(dict(data,guard=json.dumps(state))))

    def test_system_review(self):
        for key,value in [('clock','no'),('failed','one failed'),('failed',None),('root',(9000,2300)),
                          ('root',(18100,0)),('desktop','2.1~rc3-2'),('power',None),('clock',None)]:
            self.assertEqual(len(failed(dict(inputs(),**{key:value}))),1)

    def test_damaged_and_missing_records(self):
        for text in (None,'not JSON','true','[2]','{"ok":true,"ok":true}','{}'):
            self.assertFalse(status.fields(text))
            self.assertGreaterEqual(len(failed(dict(inputs(),files=text,guard=text))),10)
        state=json.loads(inputs()['files'])
        for key in state:
            self.assertEqual(failed(dict(inputs(),files=json.dumps(dict(state,**{key:1})))),{'Verify '+key})

    def test_private_status(self):
        data=inputs()
        data.update(desktop='a private value',failed='hidden-username.service failed',clock='private state')
        state=json.loads(data['guard'])
        state.update(installed='local password',info='serial number',user='private')
        data['guard']=json.dumps(state)
        result=json.dumps(status.evaluate(data))
        for word in ('private','hidden','password','serial','username'):
            self.assertNotIn(word,result)

    def test_json_and_exit_codes(self):
        for data,expected in [(inputs(),0),(dict(inputs(),clock='no'),1)]:
            output=io.StringIO()
            with patch.object(status,'collect',return_value=data),patch.object(sys,'argv',['check_board.py','--json']),contextlib.redirect_stdout(output):
                self.assertEqual(status.main(),expected)
            doc=json.loads(output.getvalue())
            self.assertEqual(doc['total'],17)
            self.assertEqual(doc['passed'],17-expected)
        with patch.object(sys,'platform','win32'),patch.object(sys,'argv',['check_board.py']),contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(status.main(),2)


if __name__=='__main__':
    unittest.main(verbosity=2)
