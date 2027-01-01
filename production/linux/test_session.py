"""No QEMU launch, firmware changes, physical devices, or network access."""
from pathlib import Path
import hashlib,sys,tempfile,unittest,os,queue
from itertools import product
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import session as app,session_window as win

class Session(unittest.TestCase):
    def test_modes(self):
        for edition,firmware,light,online,muted in product(('Open','Hardware'),('Secure','UEFI','BIOS'),(False,True),(False,True),(False,True)):
            with self.subTest(disc=edition,firmware=firmware,light=light,link=online,muted=muted):
                settings=app.profile(edition,firmware,light,online,muted)
                self.assertEqual(settings,(edition,firmware,3072 if light else 4096,
                    'user,model=virtio-net-pci'if online else 'none','none' if muted else 'dsound'))
                messages=win.strings(app,settings)
                self.assertIn('firmware'if edition=='Hardware'else 'Start here',messages[0])
                self.assertIn('signed'if firmware=='Secure'else 'Hypervisor',messages[1])
                self.assertIn('connect through'if online else 'No guest network',messages[2])
                self.assertIn('silent' if muted else 'No microphone',messages[3])
                base=Path('D:/test folder')
                file=base/('nu_OS_2.1-RC4_'+edition+'_amd64.iso')
                cmd=app.arguments(base,file,settings)
                self.assertEqual(cmd.count('-audiodev'),1)
                self.assertEqual(cmd[cmd.index('-audiodev')+1],settings[4]+',in.voices=0,id=player')
                self.assertIn('hda-output,audiodev=player',cmd)
                self.assertFalse(any('duplex'in v or 'micro'in v for v in cmd))
                self.assertEqual(cmd.count('-nic'),1)
                self.assertEqual(cmd[cmd.index('-nic')+1],settings[3])
                self.assertEqual(cmd[cmd.index('-m')+1],str(settings[2]))
                self.assertEqual(cmd.count('-drive'),1 if firmware=='BIOS'else 3)
                for j,arg in enumerate(cmd):
                    if arg=='-drive':
                        spec=cmd[j+1]
                        self.assertTrue('readonly=on'in spec or ('if=pflash'in spec and 'unit=1'in spec and 'snapshot=on'in spec))
                self.assertEqual(any('secure,value=on'in item for item in cmd),firmware=='Secure')
                self.assertEqual(any('OVMF_VARS_4M.ms.fd'in item for item in cmd),firmware=='Secure')
                self.assertEqual(any('OVMF_CODE_4M.secboot.fd'in item for item in cmd),firmware=='Secure')
                for bad in ['-virtfs','-fsdev','-netdev','hostfwd','guestfwd','-incoming','-usbdevice','-chardev','-vnc']:
                    self.assertNotIn(bad,' '.join(cmd))
                # -hda is an option token. The audio model ich9-intel-hda also ends in those letters.
                self.assertFalse(any(arg=='-hda' or arg.startswith('-hda=') for arg in cmd))
    def test_reject_unsupported(self):
        choice=app.profile('Open','Secure',True,False)
        for i,bad in enumerate(('Missing','Windows','3','internet','other')):
            args=['Open','Secure',True,False,False]
            args[i]=bad
            with self.assertRaises(ValueError):app.profile(*args)
        disc=Path('nu_OS_2.1-RC4_Open_amd64.iso')
        for folder,q in [(Path('bad,file'),choice),(Path('folder'),(*choice[:3],'user,hostfwd',choice[4])),
                         (Path('folder'),(*choice[:4],'unsupported'))]:
            with self.assertRaises(ValueError):app.arguments(folder,disc,q)
    def test_files(self):
        with tempfile.TemporaryDirectory()as root:
            top=Path(root).resolve()
            f=top/'proof'
            f.write_bytes(b'local 1')
            pin=hashlib.sha256(b'local 1').hexdigest()
            self.assertEqual(app.check_file(f,pin,7),app.stamp(f))
            for incorrect,n in [(pin,6),('invalid',7)]:
                with self.assertRaises(ValueError):app.check_file(f,incorrect,n)
            f.write_bytes(b'local 2')
            with self.assertRaises(ValueError):app.check_file(f,pin,7)
            with self.assertRaises((ValueError,OSError)):app.check_file(top/'missing',pin)
            with self.assertRaises((ValueError,OSError)):app.check_file(top,pin)
    def test_changed_during_verification(self):
        with tempfile.TemporaryDirectory()as root:
            f=Path(root).resolve()/'item'
            f.write_bytes(b'file')
            with patch.object(app,'stamp',side_effect=[(1,2,4,0),(1,3,4,2)]):
                with self.assertRaises(ValueError):app.check_file(f,hashlib.sha256(b'file').hexdigest())
    def test_launch_blocked(self):
        choice=app.profile('Open','Secure',True,False)
        with patch.object(app.subprocess,'Popen')as launch:
            with patch.object(app,'review',return_value=['none']):
                app.launch(None,choice,None,False)
                with patch.object(app,'available',return_value=(0,0)):
                    with self.assertRaises(ValueError):app.launch(None,choice,None,True)
            with patch.object(app,'review',side_effect=ValueError('Unverified image')):
                q=queue.SimpleQueue()
                win.worker(q,app,None,choice,True)
                self.assertEqual(q.get(),('Stop','Unverified image'))
            launch.assert_not_called()
    def test_memory(self):
        self.assertTrue(app.enough(3072,(5120,7680)))
        self.assertFalse(app.enough(3072,(5119,8999)))
        self.assertFalse(app.enough(3072,(6500,7679)))
    @unittest.skipUnless(sys.platform=='win32','Private Windows font')
    def test_window(self):
        face=win.register(app)
        self.assertTrue(face)
        root=win.tk.Tk()
        root.withdraw()
        choice=app.profile('Open','Secure',True,False)
        ui=win.Launcher(root,None,choice,app)
        try:
            root.update_idletasks()
            self.assertEqual(ui.family,win.FACE)
            self.assertLessEqual(root.winfo_reqwidth(),root.winfo_screenwidth())
            self.assertLessEqual(root.winfo_reqheight(),root.winfo_screenheight())
            self.assertEqual(ui.selected(),choice)
            with patch.object(ui,'begin')as begin:
                for i in [1,3,6,8]:ui.buttons[i].invoke()
                self.assertEqual(ui.selected(),('Hardware','UEFI',4096,'user,model=virtio-net-pci','dsound'))
                ui.buttons[10].invoke()
                self.assertEqual(ui.selected(),('Hardware','UEFI',4096,'user,model=virtio-net-pci','none'))
                with patch.object(win.messagebox,'askokcancel',return_value=False)as dialog:
                    ui.start()
                    dialog.assert_called_once()
                begin.assert_not_called()
                ui.verify()
                begin.assert_called_once_with(False)
                begin.reset_mock()
                ui.buttons[7].invoke()
                ui.buttons[9].invoke()
                ui.start()
                begin.assert_called_once_with(True)
            ui.busy=True
            ui.out.put(('Disc image',50))
            ui.out.put(('Done',False))
            ui.poll()
            self.assertEqual(ui.status.get(),'Files verified')
            self.assertFalse(ui.busy)
        finally:
            root.destroy()
            if face:win.release_font()
if __name__=='__main__':unittest.main(verbosity=2)
