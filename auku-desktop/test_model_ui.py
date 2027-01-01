# SPDX-License-Identifier: GPL-3.0-or-later
"""Offscreen Qt tests. Optional --live lists models and never downloads anything."""
import io
import json
import os
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
import model_ui as m
from design import STYLE

ui = QApplication.instance() or QApplication([])
ui.setStyleSheet(STYLE)
name = next(iter(m.SUGGESTIONS))
digest = 'a' * 64


def spin(dialog):
    end = time.monotonic() + 30
    while dialog.job and time.monotonic() < end:
        ui.processEvents()
        time.sleep(.005)
    if dialog.job:
        dialog.reject()
        raise TimeoutError('No result from test dialog')


class Fake:
    sock = None
    def __init__(self, host, port, timeout):
        assert (host, port) == ('127.0.0.1', 11434)

    def connect(self): pass
    def close(self): pass

    def request(self, method, path, body=b'{}', headers=None):
        data = json.loads(body)
        self.calls.append((method, path, data))
        status = 200
        if path == '/api/tags':
            reply = {'models': self.models}
        elif path == '/api/show':
            tag = data['model']
            reply = {'capabilities': ['embedding' if tag == 'embed:1' else 'completion']}
            if tag == 'hidden:2':
                reply['remote_host'] = 'remote'
        elif path == '/api/pull' and method == 'POST':
            assert data == {'model': name, 'stream': True}
            self.models.append({'name': name, 'digest': digest})
            reply = b'{"total":100,"completed":50}\n' + self.end
        else:
            status = 400
            reply = {}
        self.res = io.BytesIO(reply if isinstance(reply, bytes) else json.dumps(reply).encode())
        self.res.status = status

    def getresponse(self):
        return self.res


class ModelTests(unittest.TestCase):
    def setUp(self):
        Fake.calls = []
        Fake.end = b'{"status":"success"}\n'
        Fake.models = [
            {'name': 'small:1', 'digest': 'sha256:' + digest.upper()},
            {'name': 'cloud:2', 'digest': digest}, {'name': 'hidden:2', 'digest': digest},
            {'name': 'remote:1', 'digest': digest, 'remote_model': 'external'},
            {'name': 'embed:1', 'digest': digest}, {'name': 'wrong:1', 'digest': 'abc'}]
        p = patch.object(m.http.client, 'HTTPConnection', Fake)
        p.start()
        self.addCleanup(p.stop)
        self.d = m.AddModel(None)
        self.addCleanup(self.d.reject)
        self.d.show()
        spin(self.d)

    def test_current_model_and_keyboard(self):
        Fake.models += [{'name': 'auku_:7b', 'digest': 'b'*64, 'size': 4700000000},
                        {'name': name, 'digest': m._BASE_PIN},
                        {'name': 'alias:latest', 'digest': 'b'*64}]
        parent = QWidget()
        parent.data = {'model': 'auku_:7b'}
        d = m.AddModel(parent)
        d.show()
        spin(d)
        self.assertEqual(d.list.count(), 2)
        current = d.list.currentItem()
        self.assertIn('auku_ · 7B', current.text())
        self.assertIn('Current', current.text())
        self.assertIn('4.7 GB', current.text())
        self.assertIn('b'*64, current.toolTip())
        self.assertTrue(d.offers[name].isHidden())
        QTest.keyClick(d.list, Qt.Key_Down)
        QTest.keyClick(d.list, Qt.Key_F5)
        spin(d)
        self.assertIn('small:1', d.list.currentItem().text())
        QTest.keyClick(d.list, Qt.Key_Return)
        spin(d)
        self.assertEqual(d.selected, ('small:1', digest, 'small:1'))
        self.assertFalse(any(path == '/api/pull' for _, path, _ in Fake.calls))

    def test_alias_and_download_visibility(self):
        Fake.models = [{'name': key, 'digest': str(i)*64, 'size': 980000000}
                       for i, key in enumerate(m.SUGGESTIONS)]
        Fake.models.append(Fake.models[0].copy())
        self.d.refresh.click()
        spin(self.d)
        self.assertEqual(self.d.list.count(), 3)
        self.assertTrue(self.d.downloads.isHidden())
        self.assertIn('980 MB', self.d.list.item(0).text())
        self.assertIn('Qwen', self.d.list.item(0).text())
        self.d.use.click()
        spin(self.d)
        self.assertIsNotNone(self.d.selected)

    def test_conflicting_tags(self):
        Fake.models.append({'name': 'small:1', 'digest': 'b'*64})
        self.d.reload()
        spin(self.d)
        self.assertIn('Conflicting', self.d.status.text())
        self.assertFalse(self.d.use.isEnabled())
        self.assertTrue(self.d.downloads.isHidden())

    def test_select(self):
        self.assertEqual(self.d.list.count(), 1)
        self.d.use.click()
        spin(self.d)
        self.assertEqual(self.d.result(), m.QDialog.DialogCode.Accepted)
        self.assertEqual(self.d.selected, ('small:1', digest, 'small:1'))
        self.assertFalse(any(path == '/api/pull' for _, path, _ in Fake.calls))

    def test_changed(self):
        Fake.models[0]['digest'] = 'b' * 64
        self.d.use.click()
        spin(self.d)
        self.assertIsNone(self.d.selected)
        self.assertIn('changed', self.d.status.text())

    def test_download(self):
        self.assertTrue(self.d.buttons[name].isEnabled())
        self.d.buttons[name].click()
        spin(self.d)
        self.assertEqual(self.d.selected, (name, digest, m.SUGGESTIONS[name][0]))
        self.assertEqual(self.d.result(), m.QDialog.DialogCode.Accepted)
        self.assertEqual(sum(p == '/api/pull' for _, p, _ in Fake.calls), 1)

    def test_existing(self):
        Fake.models.append({'name': name, 'digest': digest})
        self.d.buttons[name].click()
        spin(self.d)
        self.assertTrue(self.d.status.text().startswith('Already installed'))
        self.d.refresh.click()
        spin(self.d)
        self.assertFalse(self.d.buttons[name].isEnabled())
        self.assertFalse(any(p == '/api/pull' for _, p, _ in Fake.calls))

    def test_incomplete(self):
        Fake.end = b''
        self.d.buttons[name].click()
        spin(self.d)
        self.assertIsNone(self.d.selected)
        self.assertIn('Incomplete', self.d.status.text())

    def test_cancel(self):
        job = m.Request()
        job.cancel()
        job.run('pull', (name,))
        self.assertTrue(job.events.empty())
        self.assertFalse(any(p == '/api/pull' for _, p, _ in Fake.calls))
        self.d.cancel.click()
        self.assertIsNone(self.d.selected)


if __name__ == '__main__':
    if '--live' in sys.argv:
        d = m.AddModel(None)
        d.show()
        spin(d)
        print(d.status.text(), d.list.count())
        assert d.list.count() > 0
        d.use.click()
        spin(d)
        assert d.result() == m.QDialog.DialogCode.Accepted and len(d.selected[1]) == 64
        print('Local selection verified', d.selected[0])
    else:
        unittest.main()
