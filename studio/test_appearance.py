"""Exercise the desktop in memory without changing the user's settings."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import desktop
from appearance import Appearance, Palette, contrast
from PySide6.QtGui import QColor
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication


class AppearanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or desktop.create_app()
        cls.app.setStyle('Fusion')

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = Path(folder.name) / 'appearance.json'

    def window(self):
        w = desktop.Desktop(settings_path=self.settings)
        self.addCleanup(self.dispose, w)
        w.splash.hide()
        self.app.processEvents()
        return w

    def dispose(self, w):
        w.deleteLater()
        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def pixels(self, w):
        self.app.processEvents()
        image = w.grab().toImage()
        self.assertFalse(image.isNull())
        return [image.pixelColor(x, y).getRgb()[:3]
                for y in range(3, image.height(), 9)
                for x in range(4, image.width(), 9)]

    def test_glyph_conversion_and_undo(self):
        w=self.window()
        raw=w.editor.toPlainText()
        w.convert(True)
        symbols=w.editor.toPlainText()
        self.assertIn(chr(0xe001),symbols)
        self.assertEqual(desktop.nu.compile_text(raw),desktop.nu.compile_text(symbols))
        w.geometric_face.setChecked(True)
        self.assertEqual(w.highlight.face,'Nu Geometry')
        self.assertEqual(w.editor.toPlainText(),symbols)
        w.editor.undo()
        self.assertEqual(w.editor.toPlainText(),raw)
        w.convert(True)
        w.convert(False)
        self.assertEqual(w.editor.toPlainText(),raw)

    def test_mono_ui_and_editor_survive_theme_changes(self):
        from PySide6.QtGui import QFontInfo
        w = self.window()
        for mode in ('black', 'white'):
            w.set_mode(mode)
            self.app.processEvents()
            for item in (self.app, w, w.tabs[1], w.editor, w.output, w.file,
                         w.search, w.fields['text'], w.antivirus.details,
                         w.antivirus.refresh_button, w.notation_menu):
                with self.subTest(mode=mode, widget=type(item).__name__):
                    info = QFontInfo(item.font())
                    self.assertEqual(info.family(), 'nu_ Mono')
                    self.assertTrue(info.fixedPitch())

    def test_embedded_fonts(self):
        from PySide6.QtGui import QRawFont,QFontDatabase
        for short,family in [('NuSymbols','Nu Symbols'),('NuGeometry','Nu Geometry')]:
            self.assertIn(family,QFontDatabase.families())
            font=QRawFont(str(ROOT/'sdk/fonts'/(short+'.ttf')),64)
            self.assertTrue(font.isValid())
            self.assertEqual(font.familyName(),family)
            for k in desktop.nu.NAMES.values():
                ch=chr(0xe000+k)
                self.assertTrue(font.supportsCharacter(ord(ch)))
                self.assertFalse(font.pathForGlyph(font.glyphIndexesForString(ch)[0]).isEmpty())

    def test_library_has_the_build_source(self):
        w=self.window()
        w.page(3)
        w.source_button.click()
        self.assertEqual(w.groups.currentIndex(),1)
        w.load(ROOT/'studio/System/Build.nu')
        self.assertEqual(w.current.name,'Build.nu')
        self.assertIn('verify-inputs',w.editor.toPlainText())
        self.assertIn('audit',w.editor.toPlainText())

    def test_monochrome_across_all_views(self):
        w = self.window()
        self.assertEqual(len(w.tabs), 6)
        for i, tab in enumerate(w.tabs):
            with self.subTest(page=tab.text()):
                tab.click()
                self.assertEqual(w.pages.currentIndex(), i)
                pixels = self.pixels(w)
                # Allow small differences at antialiased text edges.
                tinted = sum(max(rgb) - min(rgb) > 8 for rgb in pixels)
                self.assertLess(tinted / len(pixels), 0.001)
                self.assertLess(min(max(rgb) for rgb in pixels), 45)
                self.assertGreater(max(min(rgb) for rgb in pixels), 200)

    def test_independent_colours_and_restart(self):
        w = self.window()
        w.set_mode('white')
        original_ui = w.appearance.ui
        w.set_colour('text', '#142E74')
        self.assertEqual(w.appearance.ui, original_ui)
        w.set_colour('ui', '#971547')
        self.assertEqual(w.appearance.text.upper(), '#142E74')
        self.assertTrue(self.settings.is_file())
        other = self.window()
        self.assertEqual(other.appearance.mode, 'white')
        self.assertEqual(other.appearance.text.upper(), '#142E74')
        self.assertEqual(other.appearance.ui.upper(), '#971547')
        pixels = self.pixels(other)
        self.assertTrue(any(b > r + 40 for r, g, b in pixels), 'text colour missing')
        self.assertTrue(any(r > b + 40 for r, g, b in pixels), 'UI colour missing')
        other.restore_defaults()
        self.assert_defaults(self.window())

    def assert_defaults(self, w):
        self.assertEqual(w.appearance.mode, 'black')
        self.assertEqual(w.appearance.text.upper(), '#FFFFFF')
        self.assertEqual(w.appearance.ui.upper(), '#FFFFFF')

    def test_invalid_settings_fall_back_to_defaults(self):
        for invalid in ('{', '[]', '{"mode":"bad","text":"#FF0","ui":null}'):
            with self.subTest(invalid=invalid):
                self.settings.write_text(invalid, encoding='utf-8')
                self.assert_defaults(self.window())

    def test_preserves_studio_session_and_undo(self):
        w = self.window()
        original_path = w.current
        original_text = w.editor.toPlainText()
        w.editor.insertPlainText('# unsaved change\n')
        self.assertTrue(w.editor.find('push'))
        w.search.setText('arc')
        w.output.setPlainText('49\n8')
        w.tabs[4].click()
        w.set_colour('text', '#B4E6FF')
        w.set_colour('ui', '#FFE491')
        w.set_mode('white')
        w.restore_defaults()
        w.page(1)
        self.app.processEvents()
        self.assertEqual(w.current, original_path)
        self.assertEqual(w.output.toPlainText(), '49\n8')
        self.assertEqual(w.search.text(), 'arc')
        self.assertEqual(w.editor.textCursor().selectedText(), 'push')
        self.assertTrue(w.editor.document().isModified())
        self.assertEqual(w.editor.toPlainText(), '# unsaved change\n' + original_text)
        w.editor.undo()
        self.assertEqual(w.editor.toPlainText(), original_text)


    def test_hex_edits_and_picker_cancel(self):
        w = self.window()
        w.tabs[4].click()
        text = w.fields['text']
        text.selectAll()
        text.insert('eeddbb')
        text.editingFinished.emit()
        self.assertEqual(text.text(), '#EEDDBB')
        with patch.object(desktop.QColorDialog, 'getColor', return_value=QColor('#89D7B3')):
            w.swatches['ui'].click()
        self.assertEqual(w.fields['ui'].text(), '#89D7B3')
        saved = self.settings.read_bytes()
        with patch.object(desktop.QColorDialog, 'getColor', return_value=QColor()):
            w.swatches['text'].click()
        text.selectAll()
        text.insert('bad')
        text.editingFinished.emit()
        self.assertEqual(text.text(), '#EEDDBB')
        self.assertEqual(self.settings.read_bytes(), saved)
        w.run()
        self.assertEqual(w.output.toPlainText(), '49\n8')

    def test_readable_extremes(self):
        for mode in ('black','white'):
            for colour in ('#000000','#FFFFFF','#595959','#181846','#E9FAFA','#84CF33'):
                theme = Palette(Appearance(mode, colour, colour))
                self.assertGreaterEqual(contrast(theme.text, theme.selected), 4.5)
                self.assertGreaterEqual(contrast(theme.muted, theme.control), 4.5)
                self.assertGreaterEqual(contrast(theme.on_ui, theme.ui), 4.5)

    def test_display_preferences_survive_write_failure(self):
        w = self.window()
        w.settings_path = self.settings / 'invalid'
        self.settings.write_text('leave intact')
        w.set_colour('ui', '#88FFCC')
        self.assertIn('Could not save', w.notice.text())
        self.assertEqual(w.appearance.ui, '#88FFCC')
        self.assertEqual(self.settings.read_text(), 'leave intact')

    def test_security_panel_async(self):
        w=self.window()
        w.page(6)
        self.assertEqual(w.tabs[5].objectName(),'active')
        self.assertTrue(w.guard.waitForFinished(45000))
        self.app.processEvents()
        self.assertEqual(w.guard_grid.count(),27,w.guard_title.text())
        self.assertTrue(w.guard_refresh.isEnabled())
        self.assertIn('Checked at',w.guard_time.text())
        w.guard_refresh.click()
        self.assertTrue(w.guard.waitForFinished(45000))
        self.assertEqual(w.guard_grid.count(),27)
        w.tabs[5].click()
        self.assertEqual(w.pages.currentIndex(),5)

    def test_antivirus_ui(self):
        w=self.window()
        a=w.antivirus
        with patch.object(a,'refresh') as refresh:
            w.page(7)
            refresh.assert_called_once()
        self.assertEqual(w.tabs[5].objectName(),'active')
        a.unavailable()
        self.assertTrue(all(v.text()=='Unknown' for v in a.fields.values()))
        self.assertIn('cannot confirm',a.headline.text().lower())
        if sys.platform == 'win32':
            with patch('guard_panel.launch') as launch:
                a.open_security.click()
                launch.assert_called_once_with(w, 'Windows Security')
            for mode in ('black','white'):
                w.modes[mode].click()
                self.assertTrue(a.open_security.icon().availableSizes())
            return
        a.busy(True)
        self.assertFalse(a.folder.isEnabled())
        self.assertFalse(a.file.isEnabled())
        a.busy(False)
        self.assertTrue(a.file.isEnabled())
        for mode in ('black','white'):
            w.modes[mode].click()
            self.assertTrue(a.file.icon().availableSizes())

    def test_mode_buttons(self):
        w = self.window()
        w.tabs[4].click()
        w.modes['white'].click()
        self.assertEqual(w.appearance, Appearance('white', '#000000', '#000000'))
        self.assertTrue(w.modes['white'].isChecked())
        w.modes['black'].click()
        self.assert_defaults(w)


if __name__ == '__main__':
    unittest.main()
