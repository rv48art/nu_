"""Functional checks run in an empty, unprivileged graphical session."""
from pathlib import Path
import os,json,sys,time,platform,subprocess
assert os.geteuid()!=0 and not os.environ.get('DBUS_SESSION_BUS_ADDRESS')
base=Path('/usr/lib/nu-os')
home=Path.home()
sys.path[:0]=[str(base/'studio'),str(base/'sdk')]
import desktop,recipes,actions,game_panel,oidar_panel,assistant_panel,desk_rules,file_panel,nu_language
from PySide6.QtWidgets import QApplication,QDialog,QLineEdit,QListWidget
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFontDatabase
app=desktop.create_app()
app.setQuitOnLastWindowClosed(False)
window=desktop.Desktop()
font=app.font().family()
print('Desktop family',font,flush=True)
assert font=='nu_ Mono',font
assert window.pages.count()>=8 and 'Files' in window.dock and 'All apps' in window.dock
assert actions.available('Browser') and actions.available('Network')
print('Dock and groups',window.dock,window.menu,flush=True)
def events(times=5):
    for _ in range(times):
        app.processEvents()
        time.sleep(.025)
def shot(view,name,shape=(1440,900)):
    if shape:view.resize(*shape)
    view.show()
    events()
    view.repaint()
    img=view.grab().toImage()
    assert img.width()>480 and img.height()>280
    colors={img.pixel(x,y) for x in range(0,img.width(),7) for y in range(0,img.height(),7)}
    assert len(colors)>8,(name,len(colors))
    assert img.save(str(home/(name+'.png')))
    print('View',name,img.width(),img.height(),len(colors),flush=True)
window.resize(1440,900);window.show();events(18)
assert not window.splash.isVisible() and window.pages.currentIndex()==0
shot(window,'Home')
assert window.appearance.mode=='black' and window.appearance.ui==window.appearance.text=='#FFFFFF'
window.set_colour('ui','#E5D079')
window.set_colour('text','#D6EBF9')
assert desktop.Appearance.load(window.settings_path)==window.appearance
shot(window,'Colours')
window.change_appearance(desktop.Appearance())
window.set_mode('white')
assert window.appearance.text=='#000000'
window.change_appearance(desktop.Appearance())
window.page(1)
window.editor.setPlainText("push 6\npush 7\nmul\nprint\nhalt\n")
window.run();events(10)
print('Studio exercise',window.output.toPlainText()[:90],flush=True)
assert window.output.toPlainText().strip() in ('42','42.0')
for index,name in ((1,'Studio'),(2,'Symbols'),(4,'Appearance'),(7,'Guard')):
    window.page(index);events()
    if index==7:
        for i in range(1000):
            if window.antivirus.query.state().value==0 and window.antivirus.network.state().value==0:break
            events(1)
        title=window.antivirus.headline.text()
        print('Guard response',title,flush=True)
        assert title and 'Cannot confirm' not in title and 'ClamAV installation' not in title and 'Download' not in title
    shot(window,name)
window.page(0)
seen=[]
def search_apps():
    dlg=QApplication.activeModalWidget()
    try:
        box=dlg.findChild(QLineEdit)
        grid=dlg.findChild(QListWidget)
        box.setText('Oidar')
        names=[grid.item(i).text() for i in range(grid.count()) if not grid.item(i).isHidden()]
        seen.extend(names)
        print('Application search',len(names),flush=True)
    finally:
        if dlg:dlg.reject()
QTimer.singleShot(800,search_apps)
actions.installed(window)
assert any('Oidar' in s for s in seen),seen[:3]
for k in ('yolk','globe'):
    g=game_panel.Game(window,k,home,silent=True)
    assert len(g.scene.view)>40
    shot(g,k.capitalize(),(1080,740))
    g.scene.event(0,dt=33)
    g.close()
    events()
arcade=game_panel.Arcade(window)
assert set(arcade.cards)=={'yolk','globe'}
shot(arcade,'Arcade',(1000,655));arcade.reject()
import creator
cr=creator.Create(window)
shot(cr,'Create',(1260,790));cr.reject()
a=assistant_panel.Assistant(window)
a.ask('write code for Fibonacci using 7')
events()
shot(a,'Assistant',(1024,710));a.reject()
assert desk_rules.route('open files')[:2]==('open','files') and desk_rules.route('open guard')[0]=='guard'
print('Route',desk_rules.route('open files'),flush=True)
print('Route',desk_rules.route('open guard'),flush=True)
f=file_panel.FilePanel(window)
shot(f,'Files',(1100,735));f.reject()
o=oidar_panel.Oidar(window)
print('Oidar subscriptions',len(o.picks),'personal links',len(o.saved),flush=True)
assert len(o.picks)>0 and all(r.kind=='podcast' for r in o.picks) and not o.saved
o._browse('radio')
assert not o.rows
shot(o,'Oidar',(1080,705))
o._browse('tv')
assert not o.rows
o._browse('podcast')
assert len(o.rows)>0
shot(o,'Podcasts',(1080,705))
o._store([oidar_panel.Track('radio','Local test','test.example','https://test.example/radio')])
o.reject()
oo=oidar_panel.Oidar(window)
assert len(oo.saved)==1 and oo.saved[0].kind=='radio'
oo._store([]);oo.reject()
print('Verified custom radio link round trip without playing any media.',flush=True)
window.close();events()
print('NU-APPS-PASS',flush=True)
