"""Launch installed desktop applications with fixed argument lists."""
from pathlib import Path
import sys
from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QMessageBox

APPS = {
    'Files': ('thunar',),
    'Browser': ('firefox-esr',),
    'Terminal': ('xfce4-terminal',),
    'Writer': ('libreoffice','--writer'),
    'Calc': ('libreoffice','--calc'),
    'Music & video': ('vlc',),
    'Calculator': ('gnome-calculator',),
    'Passwords': ('keepassxc',),
    'Text editor': ('mousepad',),
    'All apps': ('xfce4-appfinder',),
    'Settings': ('xfce4-settings-manager',),
    'Network': ('nm-connection-editor',),
    'Display': ('xfce4-display-settings',),
    'Audio': ('pavucontrol',),
    'Bluetooth': ('blueman-manager',),
    'Disks': ('gnome-disks',),
    'Task manager': ('xfce4-taskmanager',),
    'Backups': ('timeshift-launcher',),
    'Power': ('xfce4-session-logout',),
    'Install nu_ OS': ('/usr/bin/calamares-install-debian',),
    'Updates': ('xfce4-terminal','--title=nu_ OS updates','--hold','-x','/usr/local/bin/nu-update'),
    'Software': ('synaptic-pkexec',),
    'Tools': ('thunar', '/usr/lib/nu-os/sdk'),
    'User guide': ('exo-open','/usr/share/doc/nu-os/index.html'),
    'Symbol guide': ('exo-open',str(Path(__file__).resolve().parents[1]/'sdk/Symbols.html')),
}

def launch(parent, name):
    if name == 'Music & video':
        return parent.open_oidar()
    if sys.platform == 'win32':
        import windows_host
        try:
            windows_host.launch(name)
        except (OSError, KeyError):
            QMessageBox.warning(parent, name, 'Could not open '+name+'. Check the installed Windows applications.')
        return
    argv=APPS[name]
    result = QProcess.startDetached(argv[0], list(argv[1:]))
    if not (result[0] if isinstance(result,tuple) else result):
        QMessageBox.warning(parent, name, 'Could not open '+name+'. Check the installed packages in System.')
