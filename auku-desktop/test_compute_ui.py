# SPDX-License-Identifier: GPL-3.0-or-later
"""Run in the prepared directory, with no network or physical sound devices."""
from pathlib import Path
import sys, os, io, json, tempfile, unittest, wave
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
os.environ['QT_QPA_PLATFORM']='offscreen'
import app, compute as c, compute_ui as ui, hardware as h, voice
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest

qt=app.QApplication.instance() or app.QApplication([])
app.setup(qt)
TOKEN='test-only-not-saved'
GPU=h.Adapter('0 · Example',4096,2400,'test','GPU-1')
FAKE=dict(cpu='Example Processor',threads=c.THREADS,memory=(16000,6000),gpus=[GPU],
          runnable=True,system='Test system',loaded=('CPU',0,4096))

def spin(until):
    for _ in range(500):
        qt.processEvents()
        if until():return
        QTest.qWait(8)
    raise AssertionError('Window did not settle')

class Devices(unittest.TestCase):
    def setUp(self):
        folder=self.enterContext(tempfile.TemporaryDirectory())
        self.path=Path(folder)/'user.dat'
        self.enterContext(patch.object(h,'inspect',return_value=FAKE))
        self.enterContext(patch.object(voice,'devices',return_value=[]))
        self.net=self.enterContext(patch.object(c.http.client,'HTTPSConnection',side_effect=AssertionError('unexpected network')))
        self.w=app.Chat(self.path,probe=False)
        self.w.show()
        self.w.status([app.e.DEFAULT])
        self.addCleanup(self.w.close)

    def dialog(self):
        d=ui.Settings(self.w)
        d.show()
        self.addCleanup(d.close)
        spin(lambda:d.info is not None)
        return d

    def test_memory_local_and_paused(self):
        panel=app.Memory(self.w)
        self.addCleanup(panel.close)
        panel.show()
        qt.processEvents()
        self.assertIn('your local profile',panel.hint.text())
        self.assertIn('six saved details',panel.hint.text())
        self.assertNotIn('Windows',panel.hint.text())
        panel.toggle.click()
        self.assertIn('temporary',panel.hint.text())
        self.assertNotIn('six saved details',panel.hint.text())
        self.assertFalse(panel.add.isEnabled())
        self.assertFalse(self.net.called)

    def test_memory_cloud_scope(self):
        self.w.endpoint=c.Endpoint(c.CLOUD,'demonstration',TOKEN)
        panel=app.Memory(self.w)
        self.addCleanup(panel.close)
        panel.show()
        qt.processEvents()
        self.assertIn('your local profile',panel.hint.text())
        self.assertIn('approved message',panel.hint.text())
        self.assertIn('Stored memories and chat history are left out.',panel.hint.text())
        self.assertNotIn('Windows',panel.hint.text())
        self.assertNotIn(TOKEN,panel.hint.text())
        self.assertFalse(self.net.called)

    def test_device_panel(self):
        d=self.dialog()
        self.assertEqual(d.device.count(),4)
        d.device.setCurrentIndex(3)
        self.assertEqual(d.device.currentData(),(2,GPU.key))
        self.assertFalse(d.keep.isEnabled())
        d.context.setCurrentIndex(0)
        d.threads.setCurrentIndex(1)
        d.apply.click()
        self.assertEqual(d.prefs['gpu'],GPU.key)
        self.assertEqual(d.prefs['context'],2048)
        self.assertEqual(d.prefs['threads'],1)
        self.assertIsNone(d.endpoint)

    def test_keyboard_and_encrypted_persistence(self):
        w=self.w
        def select():
            d=qt.activeModalWidget()
            if isinstance(d,ui.Settings):
                d.device.setCurrentIndex(1)
                d.context.setCurrentIndex(2)
                d.apply.click()
        QTimer.singleShot(100,select)
        QTimer.singleShot(1800,lambda:qt.activeModalWidget() and qt.activeModalWidget().reject())
        w.compute_btn.click()
        self.assertEqual(w.data['compute']['device'],1)
        self.assertEqual(w.data['compute']['context'],8192)
        again=app.Chat(self.path,probe=False)
        self.addCleanup(again.close)
        self.assertEqual(again.data['compute']['device'],1)
        self.assertIsNone(again.endpoint)
        self.assertNotIn(b'context',self.path.read_bytes())

    def test_local_before_network(self):
        d=self.dialog()
        d.route.button(1).click()
        d.key.setText(TOKEN)
        self.assertEqual(d.key.echoMode(),ui.QLineEdit.Password)
        d.provider.setCurrentText('OpenAI')
        self.assertEqual(d.key.text(),'')
        self.assertEqual(d.remote_model.currentText(),'')
        self.assertTrue(d.server.isReadOnly())
        d.key.setText(TOKEN)
        d.route.button(2).click()
        self.assertFalse(d.server.isReadOnly())
        self.assertEqual(d.key.text(),'')
        d.provider.setCurrentText('OpenAI compatible')
        d.server.setText('https://host.example.org/v1')
        d.key.setText(TOKEN)
        d.server.setText('https://different.example.org/v1')
        self.assertFalse(d.key.text())
        d.remote_model.setEditText('model-x')
        d.apply.click()
        self.assertEqual(d.endpoint.chat_url, 'https://different.example.org/v1/chat/completions')
        self.assertFalse(self.net.called)

    def test_draft_remains_after_review_cancel(self):
        w=self.w
        w.endpoint=c.Endpoint(c.CLOUD,'demonstration',TOKEN)
        w.controls()
        w.fill('Show me a day in the life of a bee.')
        snap=[]
        def decline():
            view=qt.activeModalWidget()
            if isinstance(view,ui.Review):
                snap.append(view.preview.toPlainText())
                view.back.click()
        QTimer.singleShot(50,decline)
        w.submit()
        self.assertEqual(len(snap),1)
        self.assertIn('life of a bee',snap[0])
        self.assertNotIn(TOKEN,snap[0])
        self.assertEqual(w.rows,[])
        self.assertFalse(w.busy)
        self.assertIn('life of a bee',w.input.toPlainText())
        self.assertFalse(self.net.called)

    def test_approval_is_per_message_and_local_tools_win(self):
        w=self.w
        w.endpoint=c.Endpoint(c.CLOUD,'demonstration',TOKEN)
        w.controls()
        w.fill('Remember that my project is called Starling')
        w.submit()
        self.assertIn('Starling',w.data['facts'][0])
        w.fill('12 + 7')
        w.submit()
        self.assertEqual(w.rows[-1]['a'],'19')
        sent=[]
        previews=[]
        def deliver(req,outbound,update):
            sent.append(outbound.body)
            update('Response')
            return 'Remember that my project is called Changed'
        def approve():
            dialog=qt.activeModalWidget()
            if isinstance(dialog,ui.Review):
                previews.append(dialog.preview.toPlainText().encode())
                dialog.send.click()
        with patch.object(c.RemoteRequest,'chat',deliver):
            for word in ('roses','birds'):
                w.fill('Give an example of '+word)
                QTimer.singleShot(70,approve)
                w.submit()
                spin(lambda:not w.busy)
            self.assertEqual(len(sent),2)
            self.assertEqual(sent,previews)
            self.assertNotIn(b'Starling',sent[0])
            self.assertNotIn(b'roses',sent[1])
            self.assertNotIn(b'Changed',sent[1])
            self.assertTrue(all(TOKEN.encode() not in body for body in sent))
            self.assertIn('Starling',w.data['facts'][0])
        self.assertFalse(self.net.called)
        self.assertNotIn(TOKEN,json.dumps(w.data))
        again=app.Chat(self.path,probe=False)
        self.addCleanup(again.close)
        self.assertIsNone(again.endpoint)
        self.assertNotIn(TOKEN,json.dumps(again.data))

    def test_secrets_and_invalid_key(self):
        w=self.w
        w.endpoint=c.Endpoint(c.CLOUD,'demonstration',TOKEN)
        with patch.object(ui.Review,'exec',return_value=True) as review:
            for prompt in ('My password is sample','Show me '+TOKEN):
                w.fill(prompt)
                w.submit()
                self.assertEqual(w.rows,[])
            self.assertFalse(review.called)
        self.assertFalse(self.net.called)

    def test_picker_does_not_send_key_to_public_list(self):
        d=self.dialog()
        d.route.button(1).click()
        d.key.setText(TOKEN)
        with patch.object(c.RemoteRequest,'models',return_value=['a','b']) as models:
            d.fetch.click()
            spin(lambda:d.net is None)
            self.assertEqual(models.call_args.args[0].key,'')
            self.assertEqual(d.remote_model.count(),2)
        d.apply.click()
        self.assertEqual(d.endpoint.key,TOKEN)
        self.assertEqual(d.key.text(),'')

    def test_voice_is_only_a_draft(self):
        self.w.fill('Draft')
        self.w.voice.words.emit('text to review')
        self.assertEqual(self.w.input.toPlainText(),'Draft text to review')
        self.assertEqual(self.w.rows,[])
        self.assertFalse(self.net.called)

    def test_audio_conversion(self):
        for fmt,width in [('Int16',2),('UInt8',1),('Int32',4),('Float',4)]:
            data=voice.pcm_wave(bytes(48000*2*width),fmt,48000,2)
            with wave.open(io.BytesIO(data),'rb') as f:
                self.assertEqual((f.getframerate(),f.getnchannels(),f.getsampwidth(),f.getnframes()),(16000,1,2,16000))
        with self.assertRaises(ValueError):voice.pcm_wave(b'','Float',48000,2)
        with self.assertRaises(ValueError):voice.pcm_wave(b'x','invalid',48000,2)

if __name__=='__main__':unittest.main()
