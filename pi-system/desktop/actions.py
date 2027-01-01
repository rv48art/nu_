"""NU workspace application bridge for existing Debian and Raspberry Pi OS sessions."""
import os,shutil,sys
from pathlib import Path
from PySide6.QtCore import QProcess,Qt,QSize
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QLineEdit,QMessageBox,QListWidget,QListWidgetItem,QListView
from PySide6.QtGui import QIcon

ROOT=Path(__file__).resolve().parents[1]
def choose(*options):
    for option in options:
        program,*args=option if isinstance(option,tuple) else (option,)
        file=shutil.which(program,path='/usr/bin:/bin:/usr/sbin:/sbin')
        if file:return (file,*args)
    return ()
def installed(parent):
    try:
        from gi.repository import Gio,GLib
        rows=[a for a in Gio.AppInfo.get_all() if a.should_show() and a.get_display_name()]
    except (ImportError,RuntimeError):
        QMessageBox.warning(parent,'Applications','Open the application menu in your desktop session.')
        return
    window=QDialog(parent)
    window.setWindowTitle('All apps')
    window.resize(min(950,max(650,parent.width()-96)),min(680,max(460,parent.height()-96)))
    form=QVBoxLayout(window);form.setContentsMargins(24,22,24,16);form.setSpacing(12)
    query=QLineEdit();query.setPlaceholderText('Find an app');query.setAccessibleName('Find an app')
    form.addWidget(query)
    grid=QListWidget();grid.setViewMode(QListView.IconMode);grid.setIconSize(QSize(44,44))
    grid.setResizeMode(QListView.Adjust);grid.setMovement(QListView.Static)
    grid.setWrapping(True);grid.setWordWrap(True);grid.setGridSize(QSize(159,112))
    grid.setAccessibleName('Installed apps');form.addWidget(grid,1)
    info=QLabel();form.addWidget(info)
    fallback=QIcon.fromTheme('application-x-executable',QIcon('/usr/share/icons/hicolor/scalable/apps/nu-os.svg'))
    for i,app in enumerate(sorted(rows,key=lambda a:a.get_display_name().casefold())):
        icon=app.get_icon();picture=fallback
        if isinstance(icon,Gio.ThemedIcon):
            for name in icon.get_names():
                if QIcon.hasThemeIcon(name):
                    picture=QIcon.fromTheme(name);break
        elif isinstance(icon,Gio.FileIcon):
            fn=icon.get_file().get_path()
            if fn and fn.startswith('/usr/share/'):picture=QIcon(fn)
        title=app.get_display_name()
        entry=QListWidgetItem(picture,title,grid)
        entry.setToolTip(title);entry.setData(Qt.UserRole,app)
        entry.setTextAlignment(Qt.AlignHCenter|Qt.AlignTop)
    def refine(text):
        visible=0;first=None
        for n in range(grid.count()):
            item=grid.item(n);ok=text.strip().casefold() in item.text().casefold()
            item.setHidden(not ok)
            if ok:
                visible+=1
                if first is None:first=item
        if first is not None:grid.setCurrentItem(first)
        info.setText(f'{visible} apps    /    Select an app to open it' if visible else 'No apps match this search.')
    def open_one(item):
        if item is None or item.isHidden() or not window.isVisible():return
        app=item.data(Qt.UserRole)
        try:
            if app.launch([],None):
                window.accept();return
        except (GLib.Error,ValueError,TypeError):pass
        QMessageBox.warning(window,'Apps','Could not open '+item.text()+'.')
    query.textChanged.connect(refine)
    query.returnPressed.connect(lambda:open_one(grid.currentItem()))
    grid.itemClicked.connect(open_one);grid.itemActivated.connect(open_one)
    refine('');query.setFocus()
    window.exec()
def table():
    # Keep launch authority in the local GUI. No downloaded commands are evaluated.
    fm=choose('pcmanfm','pcmanfm-pi','thunar','nautilus','dolphin','caja',('xdg-open',str(Path.home())))
    term=choose('x-terminal-emulator','lxterminal','xfce4-terminal','xterm')
    return {
        'Files':fm,
        'Browser':choose('firefox','firefox-esr','chromium'),
        'Terminal':term,
        'Writer':choose(('libreoffice','--writer'),'abiword','mousepad'),
        'Calc':choose(('libreoffice','--calc'),'gnumeric'),
        'Music & video':('oidar',),
        'Calculator':choose('galculator','gnome-calculator','kcalc','mate-calc'),
        'Passwords':choose('keepassxc','seahorse'),
        'Text editor':choose('mousepad','geany','gnome-text-editor','kate','pluma','leafpad'),
        'All apps':('gio',),
        'Settings':choose('rc_gui','rc-gui','xfce4-settings-manager','gnome-control-center','systemsettings','lxappearance','lxappearance-pi'),
        'Network':choose('nm-connection-editor',('gnome-control-center','network')),
        'Display':choose('raindrop','arandr','xfce4-display-settings',('gnome-control-center','display')),
        'Audio':choose('pavucontrol',('gnome-control-center','sound')),
        'Bluetooth':choose('blueman-manager',('gnome-control-center','bluetooth')),
        'Disks':choose('gnome-disks','baobab'),
        'Task manager':choose('lxtask','xfce4-taskmanager','gnome-system-monitor','ksysguard'),
        'Backups':choose('timeshift-launcher','deja-dup'),
        'Power':choose('lxsession-logout','xfce4-session-logout'),
        'Updates':term+('-e','/usr/bin/nu-update') if term else (),
        'Software':choose('rp-prefapps','synaptic-pkexec','gnome-software'),
        'Tools':('/usr/bin/xdg-open',str(ROOT/'sdk')),
        'User guide':('/usr/bin/xdg-open','/usr/share/doc/nu-os/index.html'),
        'Symbol guide':('/usr/bin/xdg-open',str(ROOT/'sdk/Symbols.html')),
    }
APPS=table()
def available(name):
    return bool(APPS.get(name))
def launch(parent,name):
    if name=='Music & video':return parent.open_oidar()
    if name=='All apps':return installed(parent)
    args=APPS.get(name)
    if args:
        result=QProcess.startDetached(args[0],list(args[1:]))
        if result[0] if isinstance(result,tuple) else result:return
    QMessageBox.warning(parent,name,'No compatible application could open this item. Check the installed packages in System.')
