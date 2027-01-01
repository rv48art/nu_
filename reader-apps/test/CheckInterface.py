# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import tempfile,hashlib,time,sys,subprocess,os,zipfile
from unittest.mock import patch
src=Path(__file__).resolve().parents[1]
if __name__!='__main__':raise RuntimeError('Run the interface check as a separate process.')
if len(sys.argv)<2:raise SystemExit('Supply a new directory for the screenshots.')
if not __debug__:raise SystemExit('Run tests without -O')
qa=Path(sys.argv[1]).absolute()
qa.mkdir(parents=True,exist_ok=False)
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(src))
import builder
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog
from PySide6.QtTest import QTest
app=builder.application()
f=builder.Window();f.show();app.processEvents()
def save(name,widget=f):
    app.processEvents();assert widget.grab().save(str(qa/('FileApps-'+name+'.png')))
def click(b):
    assert b.isEnabled() and b.isVisible(),b.text()
    QTest.mouseClick(b,Qt.MouseButton.LeftButton)
    app.processEvents()
def done():
    until=time.monotonic()+175
    while f.job is not None and time.monotonic()<until:
        app.processEvents()
        time.sleep(.025)
    assert f.job is None
    app.processEvents()
def test(sample,infile,want):
    with patch.object(QFileDialog,'getOpenFileName',return_value=(str(infile),'')):
        click(f.preview)
        done()
    assert f.popup and f.popup.isVisible(),f.resultline.text()
    result=f.popup.output.toPlainText()
    assert want==result,(want,result)
    if sample:save(sample,f.popup)
    f.popup.accept();app.processEvents()
def export(path):
    with patch.object(QFileDialog,'getSaveFileName',return_value=(str(path),'')):
        click(f.go)
        done()
    assert f.result==path and path.is_file(),f.resultline.text()
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    assert f.digest==digest and f.reveal.isVisible() and f.clip.isVisible()
    with patch.object(QFileDialog,'getSaveFileName',return_value=(str(path),'')):
        click(f.go)
        assert f.job is None and 'already exists' in f.resultline.text()
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    f.notice('')
    print('PASS GUI export',path.suffix,path.stat().st_size,digest,'collision blocked',flush=True)
d=src/'examples'
golden='Lines\n11\nBlue\n5\nRed\n3\nGold\n2\nOther\n1\n'
save('Home')
with tempfile.TemporaryDirectory(prefix='nu-qa-reader-') as name:
    work=Path(name)
    for ext in ('nu','nuapp'):
        if ext!='nu':
            with patch.object(QFileDialog,'getOpenFileName',return_value=(str(d/'Count.nuapp'),'')):
                click(f.browse)
        for t in ('txt','nufile'):test('Try' if (t=='nufile' and ext=='nu') else '',d/('Colours.'+t),golden)
    click(f.sample_buttons[0]);assert f.mode=='info'
    test('Details',d/'Colours.nufile',f"Colours.txt\nFormat\ntxt\nFamily\n5\nBytes\n54\nSHA-256\n{hashlib.sha256((d/'Colours.txt').read_bytes()).hexdigest()}\n")
    click(f.sample_buttons[2]);assert f.mode=='bytes'
    test('Bytes',d/'Colours.txt','Bytes\n54\nBlocks\n1\nLast block size\n54\nFirst byte\n66\n')
    click(f.modes.button(0))
    assert not f.go.isEnabled() and not f.preview.isEnabled()
    click(f.sample_buttons[1])
    bad=work/'Broken.nufile';bad.write_bytes((d/'Colours.nufile').read_bytes()[:-2])
    f.test(bad);done();assert not f.popup.isVisible() and f.status.text()=='Test stopped.'
    assert f.resultline.isVisible()
    test('',d/'Colours.txt',golden)
    print('PASS 4 preview combinations, 3 modes, wrong mode refusal, invalid data refusal and recovery',flush=True)
    f.resize(825,570);app.processEvents();save('Small')
    f.resize(958,715);app.processEvents()
    exe=work/'Read test.exe';export(exe)
    result=subprocess.run([exe,'--stdout',d/'Colours.nufile'],capture_output=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode==0 and result.stdout==golden.encode()
    save('Built')
    click(f.systems.button(1));f.sdk.setText('');f.jdk.setText('');app.processEvents()
    assert not f.go.isEnabled()
    f.sdk.setText('Android SDK');f.jdk.setText('JDK 17')
    save('Android')
    f.sdk.setText(os.environ['ANDROID_HOME']);f.jdk.setText(os.environ['JAVA_HOME'])
    f.identifier.setText('art.nu.occupied')
    assert not f.go.isEnabled()
    f.identifier.setText('local.reader.qatest')
    if 'apk' in sys.argv[2:]:
        dest=work/'Read test.apk'
        export(dest)
        with zipfile.ZipFile(dest) as z:
            assert z.read('assets/mode.bin')==b'\x01'
            assert z.read('assets/program.nub')==builder.reader.program(d/'Count.nu',{})
            assert all(not leaf.endswith(('p12','key','jks')) for leaf in z.namelist())
            print('PASS test package code and mode, no embedded keystore')
f.close();app.processEvents()
print('PASS nu_ File Apps GUI',flush=True)
