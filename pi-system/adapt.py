"""Port the shared workspace to a packaged desktop without changing host defaults."""
from host import *
def change(s,old,new):
    if old not in s:raise ValueError('Missing source anchor '+old[:64])
    return s.replace(old,new)
def desktop(s):
    s=change(s,'from actions import launch','from actions import launch,available')
    s=change(s,"        self.quick = self.menu.pop('quick')","""        self.quick = self.menu.pop('quick')
        self.dock = list(filter(available,self.dock))
        self.menu = {group:list(filter(available,items)) for group,items in self.menu.items()}
        self.menu = {group:items for group,items in self.menu.items() if items}
        if not available('Browser'):self.quick.remove('Firefox')""")
    s=change(s,"        h.addWidget(self.app_button('Power'))","        if available('Power'):h.addWidget(self.app_button('Power'))")
    s=change(s,"2.0 RC4    /    {platform} x86_64","2.1 RC1    /    {platform}")
    s=change(s,"""            if self.local_session and sys.platform == 'linux':
                from PySide6.QtCore import QProcess
                QProcess.startDetached('/usr/local/bin/nu-theme',[value.mode])
""","")
    return s
def guard(s):
    s=change(s,"'File watcher'","'Scan mode'")
    s=change(s,"'In memory'","'Local database'")
    s=change(s,"'On-access scanning covers /home and /media up to 100 MiB per file. '\n                   'Signature checks run every four hours and engine checks run daily when online.'",
       "'Choose files to scan on demand. FreshClam checks definitions online. Debian security updates supply new engine packages.'")
    s=change(s,"watch='Active' if d['watching'] and d['running'] else 'Review required'","watch='On demand' if d['running'] else 'Unavailable'")
    s=change(s,"engine='ClamAV '+d['installed']+' LTS'","engine='ClamAV '+d['installed']")
    s=change(s,"ok=QProcess.startDetached('/usr/bin/xfce4-terminal',\n            ['--title=nu_ Guard updates','--hold','-x','/usr/bin/sudo',COMMAND,'--update'])",
       "ok=QProcess.startDetached('/usr/bin/x-terminal-emulator',['-e','/usr/bin/nu-update','guard'])")
    s=change(s,'Review the local log with sudo journalctl -u nu-watch -u nu-scanner.','Review details in the scan output.')
    return s
def linux(s):
    s=change(s,"LIVE = Path('/run/live/medium/live/filesystem.squashfs').is_file()","LIVE = False")
    s=change(s,'2.0 RC4','2.1 RC1')
    s=change(s,"Path('/etc/nu-edition')","Path('/usr/lib/nu-os/edition')")
    s=change(s,"return 'Legacy BIOS'","return 'Platform check required' if platform.machine()=='aarch64' else 'Firmware mode unknown'")
    return s
def protection(s):
    s=change(s,"True,'Active · '","True,'On demand · '")
    s=change(s,"        if not result['watching']:return False,'File watcher off'\n","")
    s=change(s,"'Timers off'","'Check update services'")
    return s
def command(s):
    s=change(s,'games|create|yolk|globe)','assistant|oidar|games|create|yolk|globe)')
    s=change(s,'exec exo-open','exec xdg-open')
    s=change(s,'exec /usr/local/bin/nu-check','exec /usr/bin/python3 -ISB "$root/studio/system_info.py"')
    s=change(s,"echo 'nu_ OS 2.0 RC4  /  nu_ SDK 1.0.90  /  Linux x86_64'",'echo "nu_ OS 2.1 RC1  /  nu_ SDK 1.0.90  /  $(cat "$root/edition")"')
    s=change(s,'  sudo nu-verify --strict          Require encrypted storage, boot verification and updates',
          '  nu_ assistant                    Ask auku_\n  nu_ oidar                        Open the media player')
    s=change(s,'Verify LTS engine and signature updates','Request Debian and signature updates')
    s=change(s,'export PATH=/usr/local/bin:/usr/bin:/bin','export PATH=/usr/bin:/bin')
    return s
def apply(k,data):
    if k=='usr/lib/nu-os/studio/desktop.py':data=desktop(data)
    if k=='usr/lib/nu-os/studio/guard_panel.py':data=guard(data)
    if k=='usr/lib/nu-os/studio/system_info.py':data=linux(data)
    if k=='usr/lib/nu-os/studio/protection.py':data=protection(data)
    if k=='usr/bin/nu_':data=command(data)
    if k.endswith('doc/nu-os/copyright'):data=data.replace('nu_ OS 2.0 RC4','nu_ OS 2.1 RC1')
    return data.replace('/usr/local/bin/nu','/usr/bin/nu')

def arm_worker(s):
    # Keep every real system call covered. libseccomp resolves the four
    # unavailable on native arm64 to negative pseudo numbers, or -1 on error.
    s=change(s,'/lib/x86_64-linux-gnu/','/lib/aarch64-linux-gnu/')
    s=change(s,'/lib64/ld-linux-x86-64.so.2','/lib/ld-linux-aarch64.so.1')
    s=change(s,'            if nr<0 or lib.seccomp_rule_add',"""            if nr < -1 and name in ('fork','vfork','iopl','ioperm') and os.uname().machine=='aarch64':
                continue
            if nr<0 or lib.seccomp_rule_add""")
    return s
