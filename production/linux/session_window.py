"""Small, keyboard-operable Windows control panel for a disposable Linux live guest."""
from pathlib import Path
import ctypes,os,queue,sys,threading,tkinter as tk
from tkinter import font,messagebox

FACE='nu_ Mono'
FONT=Path(__file__).resolve().parents[2]/'sdk/fonts/NuMono-Regular.ttf'
PIN_FONT='18bc1f897c3a28b3be67df79a05a1c8a1348b38ba2160d21a1596810ef8ee958'
BG='#090909'
MID='#202020'
LINE='#393939'
INK='#fafafa'
GREY='#bfbfbf'

def register(app):
    app.check_file(FONT,PIN_FONT)
    return bool(ctypes.windll.gdi32.AddFontResourceExW(str(FONT),16,0))
def release_font():
    ctypes.windll.gdi32.RemoveFontResourceExW(str(FONT),16,0)
def strings(app,choice):
    program,icons=app.rules.load('linux/Screen')
    flags=dict(hardware=int(choice[0]=='Hardware'),secure=int(choice[1]=='Secure'),online=int(choice[3]!='none'),muted=int(choice[4]=='none'))
    nu=app.rules.nu
    code=nu.compile_text(program,flags)
    app.check(nu.compile_text(icons,flags)==code,'Check the two copies of the screen rules.')
    rows=nu.execute(code)
    app.check(len(rows)==4 and all(isinstance(s,str)and len(s)<=68 for s in rows),'Review session labels.')
    return rows

def worker(out,app,area,settings,start):
    last=None
    def progress(name,pos,size):
        nonlocal last
        item=(name,pos*100//size)
        if item!=last:out.put(item);last=item
    try:
        app.launch(area,settings,progress,start)
        out.put(('Done',start))
    except (OSError,ValueError,RuntimeError)as exc:
        out.put(('Stop',str(exc)[:180]))
    except Exception:
        out.put(('Stop','Check the release folder, Windows access and available memory.'))
class Launcher:
    def __init__(self,parent,area,choice,app):
        self.parent,self.app,self.area=parent,app,area
        parent.configure(bg=BG)
        parent.title('nu_ OS  /  Linux')
        parent.protocol('WM_DELETE_WINDOW',self.close)
        parent.bind('<Escape>',lambda e:self.close())
        parent.bind('<Return>',self.enter)
        self.family=FACE if FACE in font.families(parent) else 'Consolas'
        available=parent.winfo_screenheight()*96/parent.winfo_fpixels('1i')
        self.short=available<670
        self.size=8 if available<525 else 9 if available<760 else 10
        self.wrap=min(int(parent.winfo_screenwidth()*.86),int(font.Font(family=self.family,size=self.size).measure('W')*73))
        self.busy=False
        self.running=False
        self.out=queue.SimpleQueue()
        self.buttons=[]
        self.pickers=[]
        self.choices=[tk.StringVar(parent,v) for v in (choice[0],choice[1],str(choice[2]),choice[3],choice[4])]
        self.lines=[tk.StringVar(parent)for i in range(4)]
        self.status=tk.StringVar(parent)
        self.info=tk.StringVar(parent)
        screen=tk.Frame(parent,bg=BG,padx=25,pady=8 if self.short else 17)
        screen.pack(fill='both',expand=True)
        self.screen=screen
        mast=self.strip()
        self.label(mast,'nu_  /  LINUX',INK,1).pack(side='left')
        self.label(mast,'2.1 RC4     x86-64',GREY,-1).pack(side='right')
        self.label(screen,'Start a live session',INK,9).pack(anchor='w',pady=(3 if self.short else 12,1))
        self.label(screen,'Changes disappear at shutdown. Your drives and folders stay separate.',GREY).pack(anchor='w',pady=(0,4 if self.short else 12))
        self.rule()
        self.row('Disc',0,[('Open','Open'),('Hardware','Hardware')],self.lines[0])
        self.row('Firmware',1,[('Secure Boot','Secure'),('Fast UEFI','UEFI'),('Fast BIOS','BIOS')],self.lines[1])
        self.row('Memory',2,[('3 GiB','3072'),('4 GiB','4096')])
        self.row('Network',3,[('Offline','none'),('Internet','user,model=virtio-net-pci')],self.lines[2])
        self.row('Audio',4,[('Playback','dsound'),('Muted','none')],self.lines[3])
        self.rule()
        self.label(screen,self.status,INK,1).pack(anchor='w',pady=(4 if self.short else 10,2))
        msg=self.label(screen,self.info,GREY,-1)
        msg.configure(height=2,anchor='nw')
        msg.pack(anchor='w',fill='x')
        self.bar=tk.Canvas(screen,height=3,bg=MID,bd=0,highlightthickness=0)
        self.bar.pack(fill='x',pady=(3,7 if self.short else 14))
        footer=self.strip()
        self.button(footer,'Check files',self.verify).pack(side='left')
        self.button(footer,'Start Linux',self.start,True).pack(side='right')
        for v in self.choices:v.trace_add('write',self.reset)
        self.reset()
        parent.update_idletasks()
        parent.minsize(parent.winfo_reqwidth(),parent.winfo_reqheight())
        self.buttons[0].focus_set()
    def strip(self):
        row=tk.Frame(self.screen,bg=BG)
        row.pack(fill='x')
        return row
    def label(self,place,text,c=INK,delta=0):
        kw={'textvariable':text} if isinstance(text,tk.StringVar)else {'text':text}
        return tk.Label(place,bg=BG,fg=c,bd=0,anchor='w',font=(self.family,self.size+delta),
                        justify='left',wraplength=self.wrap,**kw)
    def rule(self):
        tk.Frame(self.screen,bg=LINE,height=1).pack(fill='x',pady=2 if self.short else 4)
    def row(self,label,index,items,hint=None):
        place=self.strip()
        place.configure(pady=2 if self.short else 5)
        self.label(place,label).pack(side='left')
        holder=tk.Frame(place,bg=BG)
        holder.pack(side='right')
        for title,token in items:
            b=tk.Radiobutton(holder,variable=self.choices[index],value=token,text=title,indicatoron=False,
                font=(self.family,self.size),fg=INK,bg=MID,selectcolor=INK,activeforeground=BG,
                activebackground=INK,disabledforeground='#818181',relief='flat',bd=0,
                overrelief='flat',highlightbackground=BG,highlightcolor='#9d9d9d',highlightthickness=2,
                padx=13,pady=3 if self.short else 6,takefocus=1,cursor='hand2')
            b.pack(side='left',padx=(4,0))
            self.buttons.append(b)
            self.pickers.append((index,token,b))
        if hint:self.label(self.screen,hint,GREY,-1).pack(anchor='w',pady=(0,3 if self.short else 7))
    def button(self,place,text,fn,primary=False):
        b=tk.Button(place,text=text,command=fn,font=(self.family,self.size+1),fg=BG if primary else INK,
            bg=INK if primary else MID,activebackground='#d7d7d7',activeforeground=BG,relief='flat',bd=0,
            highlightbackground=BG,highlightcolor='#9b9b9b',highlightthickness=2,padx=16,pady=8,takefocus=1,cursor='hand2')
        self.buttons.append(b)
        return b
    def enter(self,event):
        if not self.busy and event.widget in self.buttons:event.widget.invoke()
        return 'break'
    def close(self):
        if self.busy:
            self.info.set('Shut down Linux from the guest to close this window.'if self.running
                          else 'Let the integrity check finish before closing.')
            return
        self.parent.destroy()
    def selected(self):
        edition,fw,ram,net,sound=[v.get()for v in self.choices]
        self.app.check(ram in ('3072','4096') and net in ('none','user,model=virtio-net-pci') and
                       sound in ('dsound','none'),'Choose a listed option.')
        return self.app.profile(edition,fw,ram=='3072',net!='none',sound=='none')
    def meter(self,pct):
        self.bar.delete('all')
        self.bar.create_rectangle(0,0,int(self.bar.winfo_width()*pct/100),4,width=0,fill=INK)
    def reset(self,*unused):
        if self.busy:return
        choice=self.selected()
        for v,text in zip(self.lines,strings(self.app,choice)):v.set(text)
        for i,k,b in self.pickers:
            selected=self.choices[i].get()==k
            b.configure(fg=BG if selected else INK,selectcolor=INK if selected else MID,
                        background=INK if selected else MID)
        self.status.set('Ready to check')
        self.info.set('Start Linux checks the runtime and disc before opening a VM. Reading a large image can take a few minutes.')
        self.meter(0)
    def verify(self):self.begin(False)
    def start(self):
        if self.busy:return
        if self.selected()[3]!='none' and not messagebox.askokcancel('Connect this live session?',
                'Apps in Linux will be able to reach the network through this PC. Continue?',
                icon='question',parent=self.parent,default='cancel'):return
        self.begin(True)
    def begin(self,start):
        if self.busy:return
        choice=self.selected()
        self.busy=True
        self.running=False
        for b in self.buttons:b.configure(state='disabled')
        self.status.set('Checking the release')
        self.info.set('Keep the release drive connected.')
        self.meter(0)
        threading.Thread(target=worker,args=(self.out,self.app,self.area,choice,start),daemon=True).start()
        self.parent.after(80,self.poll)
    def poll(self):
        while not self.out.empty():
            name,value=self.out.get()
            if name in ('Stop','Done'):
                self.busy=self.running=False
                for b in self.buttons:b.configure(state='normal')
                if name=='Stop':
                    self.status.set('Session stopped')
                    self.info.set(value)
                    self.meter(0)
                else:
                    self.status.set('Session closed'if value else 'Files verified')
                    self.info.set('The disc and Windows runtime matched their checksums.'if not value else
                                  'This live session ended. Changes in the guest were temporary.')
                    self.meter(100)
                return
            if name=='Running':
                self.running=True
                self.status.set('Linux is starting')
                self.info.set('Use the separate QEMU window. Shut down from inside Linux when you finish.')
                self.meter(100)
            else:
                self.status.set('Checking '+name.lower()+'   '+str(value)+'%')
                self.meter(value/5 if name=='Windows runtime'else 20+value*.8)
        self.parent.after(80,self.poll)
def open_panel(area,choice,app):
    if sys.platform!='win32':raise SystemExit('The live VM window runs on Windows.')
    try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError,OSError):pass
    registered=register(app)
    try:
        root=tk.Tk()
        window=Launcher(root,area,choice,app)
        root.mainloop()
    finally:
        if registered:release_font()
