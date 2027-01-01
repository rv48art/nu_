"""Local Windows control panel for the nu_ Android emulator. All actions require a click."""
from pathlib import Path
from types import SimpleNamespace
import ctypes, os, queue, subprocess, sys, threading
import tkinter as tk
from tkinter import filedialog, font, messagebox
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
sys.path.insert(0,str(HERE))
import maintain as app

FACE='nu_ Mono'
FONT=PROJECT/'sdk/fonts/NuMono-Regular.ttf'
PIN_FONT='18bc1f897c3a28b3be67df79a05a1c8a1348b38ba2160d21a1596810ef8ee958'
PIN_PHONE='b616983d822426e1f4d48d309bac1086b82f5f4b4edfed614885cb53b249c4b4'
ROWS={'home':('nu_ Home',app.home.LABEL,'Hold an app for Delete, Home screen and Information.'),
      'guard':('nu_ Guard','0.3.11','Checks apps and scans files you choose.')}
BG='#080808'
INK='#fafafa'
MUTED='#bcbcbc'
LINE='#303030'
PANEL='#141414'

def private_font():
    if sys.platform!='win32':return False
    app.require(FONT.is_file() and FONT.resolve()==FONT and app.digest(FONT)==PIN_FONT,'Check the nu_ Mono font')
    return bool(ctypes.windll.gdi32.AddFontResourceExW(str(FONT),16,0))
def release_font():
    if sys.platform=='win32':ctypes.windll.gdi32.RemoveFontResourceExW(str(FONT),16,0)
def reviewed_sdk():
    for path in (Path.home()/'.cache/rv48-android-build/sdk',Path.home()/'AppData/Local/Android/Sdk'):
        try:
            if app.sdk_verified(path/'platform-tools/adb.exe'):return path
        except OSError:pass
    return None

def policy(busy=False,checked=False,available=False,consent=False):
    return app.nu_rules.decide('android/Panel',busy=busy,checked=checked,available=available,consent=consent)

def read_states(receipt):
    app.require(receipt['system']=='NU17RC05' and set(receipt['applications'])==set(ROWS),'Check both apps')
    result={}
    for k,row in receipt['applications'].items():
        value=row.get('after',row['before'])
        name,old,oldsha,new,newsha,_,_=app.MODULES[k]
        current=value['action']=='current'
        app.require(value['package']==name and (
            current and type(value['version'])is int and value['version']==new and value['sha256']==newsha or
            not receipt['apply'] and value['action']=='available' and
            app.eligible_source(k,value['version'],value['sha256']) is not None
        ),'Recheck the application status')
        result[k]='Up to date' if current else 'Available'
    return result

def report(done,msg,kind=''):
    done.put((kind or 'note',msg))

def service(done,packages,sdk,slot,expected):
    def events(*parts,**unused):
        msg=' '.join(map(str,parts))
        if msg.startswith('Installing'):report(done,'Installing '+msg.split('_',1)[-1].replace('_',' ').replace('.apk','')+' ...')
        elif msg.startswith('Verified virtual'):report(done,'Checking the installed apps and system copies ...')
        elif msg.startswith('Verified'):report(done,'Checking the updated apps ...')
    try:
        app.require(sdk is not None,'Choose Android SDK Platform-Tools 37.0.1.')
        app.require(type(slot)is int and 0<=slot<=2,'Choose a virtual phone slot.')
        args=SimpleNamespace(adb=sdk/'platform-tools/adb.exe',packages=packages,slot=slot,
            apply=expected is not None,only='both',profile=None if expected is None else expected[0],receipt=None)
        receipt,identity=app.main(args,notify=events,expected=expected)
        report(done,(read_states(receipt),identity,receipt['apply']),'done')
    except (OSError,ValueError,TypeError,IndexError,AttributeError,KeyError,subprocess.SubprocessError) as err:
        msg=str(err) if isinstance(err,ValueError) else 'Check the release folder, SDK and virtual phone. Try again.'
        report(done,msg[:175],'error')
    except Exception:
        report(done,'Check the virtual phone and local release files.','error')

class Panel:
    def __init__(self,root,packages,launcher,sdk=None):
        self.root=root
        self.packages=packages
        self.launcher=launcher
        self.sdk=sdk
        self.report=queue.Queue()
        self.busy=False
        self.review=None
        self.offered=False
        self.slot=tk.IntVar(root,value=0)
        self.results={}
        self.buttons=[]
        self.details=tk.StringVar(root)
        self.headline=tk.StringVar(root)
        self.sdk_status=tk.StringVar(root)
        self.activity=tk.StringVar(root)
        root.title('nu_ OS   /   Android updates')
        root.configure(bg=BG)
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.bind('<Escape>',lambda e:self.close())
        root.columnconfigure(0,weight=1)
        self.face=FACE if FACE in font.families(root)else 'Consolas'
        self.unit=max(1.,root.winfo_fpixels('1i')/96)
        self.gap=round(self.unit*20)
        self.body=body=tk.Frame(root,bg=BG)
        body.grid(row=0,column=0,padx=self.gap,pady=(self.gap,round(self.gap*.6)),sticky='nsew')
        body.columnconfigure(0,weight=1)
        top=self.strip(0)
        self.label(top,'nu_ OS',size=17).pack(side='left')
        self.label(top,'ANDROID 17   /   EMULATOR',MUTED,9).pack(side='right')
        self.line(1)
        self.label(body,'App updates',size=21).grid(row=2,column=0,sticky='w',pady=(3,2))
        self.label(body,'Start nu_ Phone and wait for Home. Then check the selected slot.',MUTED).grid(
            row=3,column=0,sticky='w',pady=(0,12))
        target=self.strip(4)
        self.label(target,'Slot',MUTED).pack(side='left',padx=(0,9))
        for i in range(3):
            b=tk.Radiobutton(target,text=('0  Default','1','2')[i],value=i,indicatoron=False,variable=self.slot,
                command=self.reset,bg=PANEL,fg=INK,selectcolor='#4c4c4c',activebackground=LINE,activeforeground=INK,
                padx=13,pady=6,font=(self.face,10),bd=0,relief='flat',highlightbackground=BG,
                highlightcolor=INK,highlightthickness=1,takefocus=True,cursor='hand2')
            b.pack(side='left',padx=(0,4))
            self.buttons.append(b)
        self.button(target,'Open nu_ Phone',self.start).pack(side='right')
        self.line(5)
        for i,(key,(name,version,what)) in enumerate(ROWS.items()):
            v=tk.StringVar(root)
            self.results[key]=v
            row=self.strip(6+i*2)
            self.label(row,name,size=13).pack(side='left')
            self.label(row,'  '+version,MUTED).pack(side='left')
            self.label(row,v).pack(side='right')
            self.label(body,what,MUTED,9).grid(row=7+i*2,column=0,sticky='w',pady=(2,12 if i==0 else 0))
        self.line(10)
        state=self.strip(11)
        self.label(state,self.sdk_status,MUTED,9).pack(side='left')
        self.button(state,'Choose SDK',self.folder).pack(side='right')
        self.notice=box=tk.Frame(body,bg=PANEL,padx=12,pady=10)
        box.grid(row=12,column=0,sticky='ew',pady=(10,14))
        box.columnconfigure(0,weight=1)
        self.label(box,self.headline,INK,11).grid(row=0,column=0,sticky='w')
        self.label(box,self.details,MUTED,9,wrap=580).grid(row=1,column=0,sticky='w',pady=(5,0))
        action=self.strip(13)
        self.label(action,self.activity,MUTED,9).pack(side='left')
        self.main=self.button(action,'Check apps',self.check,True)
        self.main.pack(side='right')
        self.reset()
        root.update_idletasks()
        root.resizable(False,False)
        root.bind('<Return>',self.enter)
        self.main.focus_set()
    def enter(self,event):
        if event.widget in self.buttons:
            event.widget.invoke()
            return 'break'
    def close(self):
        if self.busy:self.activity.set('Wait for the check to finish.')
        else:self.root.destroy()
    def label(self,parent,text,color=INK,size=10,wrap=0):
        kw={'textvariable':text} if isinstance(text,tk.Variable) else {'text':text}
        return tk.Label(parent,bg=parent['bg'],fg=color,font=(self.face,size),anchor='w',justify='left',
            wraplength=round(wrap*self.unit),padx=0,pady=0,**kw)
    def strip(self,row):
        line=tk.Frame(self.body,bg=BG)
        line.grid(row=row,column=0,sticky='ew')
        return line
    def line(self,row):
        tk.Frame(self.body,bg=LINE,height=1).grid(row=row,column=0,sticky='ew',pady=12)
    def button(self,parent,text,command,primary=False):
        b=tk.Button(parent,text=text,command=command,relief='flat',bg=INK if primary else PANEL,
            fg=BG if primary else INK,font=(self.face,10),bd=0,activeforeground=BG,
            activebackground=MUTED,padx=15,pady=7,highlightthickness=1,highlightbackground=BG,
            highlightcolor='#999999',cursor='hand2',takefocus=True)
        self.buttons.append(b)
        return b
    def note(self,title,detail):
        self.headline.set(title)
        self.details.set(detail)
    def reset(self):
        self.review=None
        self.offered=False
        self.main.config(text='Check apps')
        for v in self.results.values():v.set('Unchecked')
        self.activity.set('Local files   /   Private build')
        self.sdk_status.set('SDK   /   '+('37.0.1 verified' if self.sdk else 'Select your SDK folder'))
        self.note('Ready to check slot '+str(self.slot.get()),'Only the selected emulator can receive these two apps. Your physical phone stays untouched.')
    def folder(self):
        if self.busy:return
        p=filedialog.askdirectory(parent=self.root,mustexist=True,title='Select the Android SDK folder')
        if not p:return
        self.sdk=None
        candidate=Path(p)
        if candidate.name=='platform-tools':candidate=candidate.parent
        try:
            if app.sdk_verified(candidate/'platform-tools/adb.exe'):self.sdk=candidate
        except OSError:pass
        self.reset()
        if not self.sdk:self.note('SDK unavailable','Select the Windows SDK with the reviewed 37.0.1 platform tools.')
    def start(self):
        if self.busy:return
        self.reset()
        try:
            p=self.launcher
            app.require(p.is_file() and p.resolve()==p and app.digest(p)==PIN_PHONE,'Launcher mismatch')
            subprocess.Popen([str(p)],cwd=p.parent)
            self.note('Open the phone window','Choose Start phone and wait for Home. The standard launcher uses slot 0.')
        except (ValueError,OSError):
            self.note('Launcher unavailable','Keep the original Android 17 RC3 folder alongside this release.')
    def check(self):
        if self.busy:return
        if not self.sdk:
            self.folder()
            if not self.sdk:return
        verified=self.review is not None
        stage=policy(self.busy,verified,self.offered,False)
        if stage=='offer':
            names=' and '.join(ROWS[k][0]for k,v in self.results.items() if v.get()=='Available')
            if not messagebox.askokcancel('Install on the virtual phone?',
                'Update '+names+' on emulator slot '+str(self.slot.get())+'?\n\nSave your work first. Updated apps may restart. Existing app data is kept.',
                parent=self.root,default='cancel'):return
            stage=policy(self.busy,verified,self.offered,True)
        expected=self.review if stage=='apply' else None
        self.reset()
        self.busy=True
        for b in self.buttons:b.config(state='disabled')
        self.main.config(text='Please wait')
        self.activity.set('Keep the virtual phone open.')
        self.note('Updating apps' if expected else 'Checking apps','Verifying both local packages ...')
        threading.Thread(target=service,args=(self.report,self.packages,self.sdk,self.slot.get(),expected),daemon=False).start()
        self.root.after(70,self.poll)
    def poll(self):
        while self.busy:
            try:kind,data=self.report.get_nowait()
            except queue.Empty:
                self.root.after(85,self.poll)
                return
            if kind=='note':
                self.details.set(data)
                continue
            self.busy=False
            for b in self.buttons:b.config(state='normal')
            self.reset()
            if kind=='error':
                self.note('Check stopped',data)
                self.activity.set('Check again before updating.')
                return
            states,review,applied=data
            self.review=review
            for k,v in states.items():self.results[k].set(v)
            self.offered='Available' in states.values()
            if self.offered:
                self.note('Updates available','Save your work before installing. Android may restart the updated apps.')
                self.main.config(text='Review updates')
            else:
                self.note('Updates installed' if applied else 'Both apps are current',
                    'On Home or All apps, touch and hold an app to see its options. System apps stay protected.')
                self.main.config(text='Check again')

def main():
    if sys.platform!='win32':raise SystemExit('Open this tool on Windows.')
    try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (OSError,AttributeError):pass
    installed=private_font()
    try:
        root=tk.Tk()
        root.withdraw()
        # Distribution layout: 2.1-rc4/Source/production/android and 2.1-rc4/Android/Updates.
        Panel(root,PROJECT.parent/'Android/Updates',PROJECT.parent.parent/'android-17-rc3/nu_ Phone.exe',reviewed_sdk())
        root.deiconify()
        root.mainloop()
    finally:
        if installed:release_font()

if __name__=='__main__':main()
