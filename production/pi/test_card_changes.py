"""Small offline fixtures for the Pi image transfer. No block device access."""
from pathlib import Path
import hashlib
import io
import lzma
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).absolute().parent))
import card_changes as c


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Operations(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.area=Path(work.name).resolve()
        self.old=bytes(c.STEP)
        self.a=b'A'*c.PAGE
        self.b=b'B'*c.PAGE
        self.new=self.a+self.old[c.PAGE:-c.PAGE]+self.b

    def test_identity(self):
        op=c.differences(self.old,self.old)
        self.assertEqual(op,bytes(c.BITMAP))
        self.assertEqual(c.apply(self.old,io.BytesIO(op)),self.old)

    def test_changed_pages(self):
        for changed in [self.new,self.a*c.GROUP,(self.a+bytes(c.PAGE))*(c.GROUP//2)]:
            op=c.differences(self.old,changed)
            self.assertEqual(c.apply(self.old,io.BytesIO(op)),changed)
            with self.assertRaises(ValueError):
                c.apply(changed,io.BytesIO(op))
        self.assertEqual(len(c.differences(self.old,self.new)),c.BITMAP+2*c.PAGE)

    def test_truncation(self):
        op=c.differences(self.old,self.new)
        for end in (0,1,c.BITMAP,c.BITMAP+c.PAGE,len(op)-1):
            with self.assertRaises(ValueError):
                c.apply(self.old,io.BytesIO(op[:end]))
        with self.assertRaises(ValueError):
            c.differences(self.old,self.new[:-1])

    def test_compressed_inputs(self):
        f=self.area/'sample.xz'
        a=lzma.compress(self.new,preset=1)
        f.write_bytes(a)
        with c.archive(f,len(a),sha(a)) as reader:
            self.assertEqual(reader.read(),self.new)
        for length,pin in [(len(a)+1,sha(a)),(len(a),'0'*64)]:
            with self.assertRaises(ValueError), c.archive(f,length,pin):
                pass
        with self.assertRaises(ValueError),c.archive(f,len(a),sha(a)) as reader:
            reader.read(5)

    def test_destination(self):
        current=self.area/'current'
        current.mkdir()
        with self.assertRaises(ValueError):
            c.area(current,current)
        for name in (c.FILE,c.FILE+'.partial'):
            p=self.area/name
            p.write_bytes(b'preserve')
            with self.assertRaises(ValueError):
                c.area(self.area,current)
            self.assertEqual(p.read_bytes(),b'preserve')

    def test_record(self):
        disk=self.layout()
        c.check_table(disk)
        for offset in (440,450,510):
            broken=bytearray(disk)
            broken[offset]^=1
            with self.assertRaises(ValueError):
                c.check_table(broken)

    def layout(self):
        disk=bytearray(self.old)
        disk[510:512]=b'\x55\xaa'
        disk[440:444]=bytes.fromhex('bf305d8c')
        struct.pack_into('<B3xII',disk,450,12,16384,1048576)
        struct.pack_into('<B3xII',disk,466,131,1064960,18694144)
        return bytes(disk)

    def fixture(self):
        after=bytearray(self.new)
        after[1080:1082]=b'\x53\xef'
        after[1128:1144]=bytes.fromhex('0c21954b9817454cb6b7bf132b445f21')
        boot=self.layout()
        base=boot+self.old+self.old
        desired=boot+self.a*c.GROUP+after
        changes=c.STAMP+b''.join(c.differences(base[i:i+c.STEP],desired[i:i+c.STEP])
                                  for i in range(0,len(base),c.STEP))
        options=dict(LENGTH=len(base),FIRM_START=c.STEP,ROOT=2*c.STEP,BEFORE=sha(base),
                     FIRMWARE=sha(self.a*c.GROUP),RAW=sha(desired))
        return options,base,desired,changes

    def test_complete_replay(self):
        options,base,desired,changes=self.fixture()
        with patch.multiple(c,**options):
            result=b''.join(c.groups(io.BytesIO(base),io.BytesIO(changes)))
            self.assertEqual(result,desired)
            output=self.area/'miniature.img.xz'
            packed=lzma.compress(desired,preset=3,check=lzma.CHECK_CRC64)
            output.write_bytes(packed)
            c.expanded(output,len(packed),sha(packed))

    def test_damaged_replay(self):
        options,base,_,changes=self.fixture()
        with patch.multiple(c,**options):
            for source,ops in [(base[1:],changes),(base+b'1',changes),(base,changes[1:]),
                               (base,changes[:-1]),(base,changes+b'!'),(base,changes[:-1]+b'!')]:
                with self.assertRaises(ValueError):
                    list(c.groups(io.BytesIO(source),io.BytesIO(ops)))
        for key in ('RAW','BEFORE','FIRMWARE'):
            values=dict(options)
            values[key]='0'*64
            with patch.multiple(c,**values),self.assertRaises(ValueError):
                list(c.groups(io.BytesIO(base),io.BytesIO(changes)))

    def test_writer_and_no_overwrite(self):
        options,base,desired,changes=self.fixture()
        space=type('Space',(),dict(free=12*1024**3))
        released=self.area/'Released'
        released.mkdir()
        with patch.multiple(c,**options),patch.object(c.shutil,'disk_usage',return_value=space):
            c.output(c.groups(io.BytesIO(base),io.BytesIO(changes)),self.area,released)
            output=self.area/c.FILE
            self.assertEqual(lzma.decompress(output.read_bytes()),desired)
            with self.assertRaises(ValueError):
                c.output(iter(()),self.area,released)
            self.assertEqual(lzma.decompress(output.read_bytes()),desired)


if __name__=='__main__':
    unittest.main()
