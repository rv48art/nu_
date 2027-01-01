// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Text;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Windows.Forms;
using System.Threading;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Collections.Generic;

namespace NuPhone {
 internal class Key : Button {
    public bool primary,outline;
    private bool over,down;
    public Key(string label, EventHandler action){
        Text=label;
        AccessibleName=label;
        Click+=action;
        UseCompatibleTextRendering=true;
        Cursor=Cursors.Hand;
        SetStyle(ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.UserPaint,true);
        TabStop=true;
        BackColor=Color.FromArgb(8,8,8);
    }
    protected override void OnMouseEnter(EventArgs e){over=true;Invalidate();base.OnMouseEnter(e);}
    protected override void OnMouseLeave(EventArgs e){over=down=false;Invalidate();base.OnMouseLeave(e);}
    protected override void OnMouseDown(MouseEventArgs e){down=true;Invalidate();base.OnMouseDown(e);}
    protected override void OnMouseUp(MouseEventArgs e){down=false;Invalidate();base.OnMouseUp(e);}
    public static GraphicsPath Box(RectangleF r,float v){
        var p=new GraphicsPath();
        p.AddArc(r.Left,r.Top,v,v,180,90);
        p.AddArc(r.Right-v,r.Top,v,v,270,90);
        p.AddArc(r.Right-v,r.Bottom-v,v,v,0,90);
        p.AddArc(r.Left,r.Bottom-v,v,v,90,90);
        p.CloseFigure();return p;
    }
    protected override void OnPaint(PaintEventArgs e){
        Graphics g=e.Graphics;
        g.Clear(BackColor);
        g.SmoothingMode=SmoothingMode.AntiAlias;
        g.TextRenderingHint=TextRenderingHint.AntiAliasGridFit;
        int n=(primary?(down?192:over?229:250):(down?60:over?42:8));
        if(!Enabled)n=24;
        using(var path=Box(new RectangleF(1,1,Width-3,Height-3),Math.Min(18,Height/2)))
        using(var face=new SolidBrush(Color.FromArgb(n,n,n)))
        using(var edge=new Pen(Focused?Color.White:Color.FromArgb(74,74,74),Focused?2:1))
        using(var format=new StringFormat{Alignment=StringAlignment.Center,LineAlignment=StringAlignment.Center}){
            g.FillPath(face,path);
            if(!primary && (outline||Focused))g.DrawPath(edge,path);
            g.DrawString(Text,Font,!Enabled?Brushes.Gray:primary?Brushes.Black:Brushes.White,ClientRectangle,format);
            if(Focused && primary)g.DrawLine(Pens.Black,Width*.34f,Height-8,Width*.66f,Height-8);
        }
    }
 }
 internal sealed class PanelWindow : Form {
    private readonly Phone phone;
    private readonly PrivateFontCollection fonts=new PrivateFontCollection();
    private readonly IntPtr type,fontRegistration;
    [DllImport("gdi32.dll",SetLastError=true)]
    private static extern IntPtr AddFontMemResourceEx(IntPtr data,uint count,IntPtr reserved,ref uint installed);
    [DllImport("gdi32.dll")]
    private static extern bool RemoveFontMemResourceEx(IntPtr font);
    private readonly float scale;
    private readonly List<Key> keys=new List<Key>();
    private string status;
    private int percent;
    private bool running;
    private readonly Color white=Color.FromArgb(248,248,248),soft=Color.FromArgb(181,181,181);
    private string[] L {get{return phone.manifest.labels;}}
    private int N(float x){return (int)Math.Round(x*scale);}
    private Font F(float size){return new Font(fonts.Families[0],N(size),FontStyle.Regular,GraphicsUnit.Pixel);}
    private void Caption(Graphics g,string value,int x,int y,int size,Color c,int width=645,int height=40){
        using(var f=F(size))
        using(var b=new SolidBrush(c))
        using(var sf=new StringFormat{Trimming=StringTrimming.EllipsisCharacter,Alignment=StringAlignment.Near})
            g.DrawString(value,f,b,new RectangleF(N(x),N(y),N(width),N(height)),sf);
    }
    private Key Add(string name,int x,int y,int w,int h,EventHandler job,bool main=false,bool edge=true,int size=15){
        var k=new Key(name,job){primary=main,outline=edge,Font=F(size)};
        k.SetBounds(N(x),N(y),N(w),N(h));
        Controls.Add(k);keys.Add(k);
        return k;
    }
    public PanelWindow(Phone target){
        phone=target;
        using(var r=Assembly.GetExecutingAssembly().GetManifestResourceStream("Font"))
        using(var bin=new BinaryReader(r)){
            byte[] data=bin.ReadBytes((int)r.Length);
            type=Marshal.AllocCoTaskMem(data.Length);
            Marshal.Copy(data,0,type,data.Length);
            uint registered=0;
            fontRegistration=AddFontMemResourceEx(type,(uint)data.Length,IntPtr.Zero,ref registered);
            fonts.AddMemoryFont(type,data.Length);
        }
        Text="nu_ OS   /   Android 17   /   RC3";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        using(var g=CreateGraphics())scale=Math.Max(0.82f,Math.Min(g.DpiX/96f,Math.Min(Screen.FromControl(this).WorkingArea.Width/760f,Screen.FromControl(this).WorkingArea.Height/568f)));
        AutoScaleMode=AutoScaleMode.None;
        BackColor=Color.FromArgb(8,8,8);
        ClientSize=new Size(N(716),N(492));
        StartPosition=FormStartPosition.CenterScreen;
        FormBorderStyle=FormBorderStyle.FixedSingle;
        MaximizeBox=false;
        DoubleBuffered=true;
        var start=Add(L[2],38,307,216,57,(s,e)=>Work("start"),true,true,17);
        AcceptButton=start;
        Add(L[3],267,307,173,57,(s,e)=>Work("check"));
        Add(L[5],453,307,149,57,(s,e)=>Work("stop"));
        Add(phone.CanPrepare||phone.HasRuntime?"Phone cache":"Startup cache",214,32,155,40,(s,e)=>Work(phone.CanPrepare||phone.HasRuntime?"apps":"core"),false,true,14);
        Add("Full copy",382,32,151,40,(s,e)=>Work("cache"),false,true,14);
        Add(L[4],549,32,128,40,(s,e)=>Options(),false,true,14);
        Add("Status",598,415,80,40,(s,e)=>Work("status"),false,false,13);
        status=Phone.SdkReady(phone.sdk)?(phone.Cached?"Local system copy":phone.HasRuntime?"Phone cache   ·   Keep the original drive connected":phone.HasCore?"Startup cache   ·   Keep the original drive connected":L[6]):"Choose your Android SDK folder in Settings.";
        FormClosing+=delegate(object src,FormClosingEventArgs e){
            if(running&&e.CloseReason==CloseReason.UserClosing){
                e.Cancel=true;status="Please let this operation finish.";Invalidate();
            }
        };

        KeyPreview=true;
        KeyDown+=(s,e)=>{if(e.KeyCode==Keys.F1&&!running)Options();};
    }
    private bool released;
    protected override void Dispose(bool disposing){
        base.Dispose(disposing);
        if(disposing&&!released){
            released=true;
            fonts.Dispose();if(fontRegistration!=IntPtr.Zero)RemoveFontMemResourceEx(fontRegistration);
            Marshal.FreeCoTaskMem(type);
        }
    }
    protected override void OnPaint(PaintEventArgs e){
        base.OnPaint(e);
        var g=e.Graphics;
        g.SmoothingMode=SmoothingMode.AntiAlias;
        g.TextRenderingHint=TextRenderingHint.AntiAliasGridFit;
        Caption(g,L[0],34,23,42,white,480,60);
        Caption(g,L[14]+"   /   "+phone.manifest.build,37,87,13,soft);
        using(var edge=new Pen(Color.FromArgb(59,59,59),1)){
            g.DrawLine(edge,N(38),N(129),N(677),N(129));
            g.DrawLine(edge,N(38),N(395),N(677),N(395));
            g.DrawLine(edge,N(246),N(216),N(246),N(269));
            g.DrawLine(edge,N(441),N(216),N(441),N(269));
        }
        Caption(g,L[1],36,150,26,white,325);
        Caption(g,"x86_64  /  "+(phone.graphics=="host"?L[7]:L[8]),363,158,14,soft,321);
        string[] values={phone.manifest.apps.Length.ToString(),(phone.memory/1024)+" GiB",phone.disk+" GiB"};
        string[] metrics={"Apps and games","Memory","Phone storage"};
        int[] cols={36,276,473};
        for(int i=0;i<3;i++){
            Caption(g,values[i],cols[i],211,23,white,181);
            Caption(g,metrics[i],cols[i],246,14,soft,185);
        }
        if(percent>0)using(var pen=new Pen(white,2))g.DrawLine(pen,N(38),N(395),N(38+639*Math.Min(percent,100)/100f),N(395));
        Caption(g,status,36,416,14,percent<0?white:soft,549,64);
    }
    private void Output(string note,int pct){
        if(IsDisposed||!IsHandleCreated)return;
        BeginInvoke((Action)delegate{status=note;percent=pct;Invalidate();});
    }
    private void Work(string cmd){
        if(running)return;
        if(cmd=="apps"){
            if(phone.Cached)cmd="check";
            else if(!phone.HasRuntime&&MessageBox.Show(this,"Keep Android, auku_, Guard and app startup files on this computer? Allow "+phone.RuntimeGiB+" GiB beyond phone storage. Keep the original drive connected for game and media files.\n\n"+phone.folder,"nu_ OS   /   Phone cache",MessageBoxButtons.OKCancel,MessageBoxIcon.Question)!=DialogResult.OK)return;
        }
        if(cmd=="core"){
            if(phone.Cached)cmd="check";
            else if(!phone.HasCore&&MessageBox.Show(this,"Keep Android’s startup files on this computer? Allow 2 GiB beyond phone storage. Apps still use the original drive. Keep it connected at the same path.\n\n"+phone.folder,"nu_ OS   /   Startup cache",MessageBoxButtons.OKCancel,MessageBoxIcon.Question)!=DialogResult.OK)return;
        }
        if(cmd=="cache"){
            if(phone.Cached)cmd="check";
            else if(MessageBox.Show(this,"Keep a faster local copy of Android in your phone data folder? This needs up to "+phone.CacheGiB+" GiB in addition to the phone storage. The original build stays where it is.\n\n"+phone.folder,"nu_ OS   /   Local copy",MessageBoxButtons.OKCancel,MessageBoxIcon.Question)!=DialogResult.OK)return;
        }
        if(cmd=="stop" && MessageBox.Show(this,"Switch off this virtual phone? Save your work in Android first.","nu_ OS",MessageBoxButtons.OKCancel,MessageBoxIcon.Question)!=DialogResult.OK)return;
        if((cmd=="start"||cmd=="apps"||cmd=="core"||cmd=="cache")&&!Phone.SdkReady(phone.sdk)){Options();return;}
        running=true;percent=0;
        status=cmd=="apps"?"Preparing Android and app files…":cmd=="core"?"Preparing startup files…":cmd=="cache"?"Preparing a local copy…":cmd=="check"?"Reading every system file. This can take several minutes.":cmd=="stop"?"Checking phone identity before shutdown.":"Checking phone configuration…";
        foreach(var k in keys)k.Enabled=false;
        Invalidate();
        phone.progress=Output;
        ThreadPool.QueueUserWorkItem(delegate(object state){
            string error=null;
            try{phone.Execute(cmd);}catch(Exception ex){error=ex.Message;}
            if(!IsDisposed&&IsHandleCreated)BeginInvoke((Action)delegate{
                running=false;
                foreach(var k in keys)k.Enabled=true;
                if(error!=null){status="Review   ·   "+error;percent=-1;}
                Invalidate();
            });
        });
    }
    private Label Field(Form dialog,string text,int x,int y,int w,int size=14){
        var l=new Label{Text=text,UseCompatibleTextRendering=true,ForeColor=soft,Font=F(size),TextAlign=ContentAlignment.MiddleLeft};
        l.SetBounds(N(x),N(y),N(w),N(25));dialog.Controls.Add(l);return l;
    }
    private sealed class Choice : Key {
        private readonly string[] options;
        private readonly string label;
        public int SelectedIndex {get; private set;}
        public Choice(string name,string selected,string[] list,Font font):base(selected,delegate{}){
            options=list;label=name;Font=font;outline=true;
            Choose(Math.Max(0,Array.IndexOf(options,selected)));
            Click+=delegate {
                var menu=new ContextMenuStrip{
                    Font=Font,BackColor=Color.FromArgb(32,32,32),ForeColor=Color.White,
                    RenderMode=ToolStripRenderMode.System,ShowImageMargin=false,ShowCheckMargin=true
                };
                for(int i=0;i<options.Length;i++){
                    int k=i;
                    var item=new ToolStripMenuItem(options[k]){Checked=k==SelectedIndex,Font=Font};
                    item.Click+=delegate {Choose(k);};
                    menu.Items.Add(item);
                }
                menu.Closed+=delegate {BeginInvoke((Action)delegate{menu.Dispose();});};
                menu.Show(this,new Point(0,Height));
            };
        }
        private void Choose(int n){
            SelectedIndex=n;
            Text=options[n];
            AccessibleName=label+"  "+Text;AccessibleDescription="Open for choices";
            Invalidate();
        }
        protected override void OnPaint(PaintEventArgs e){
            base.OnPaint(e);
            float s=Height/38f;
            using(var line=new Pen(Enabled?Color.White:Color.Gray,1.3f*s)){
                float right=Width-17*s, mid=Height*.5f;
                e.Graphics.DrawLines(line,new PointF[]{new PointF(right-4*s,mid-2*s),new PointF(right,mid+2*s),new PointF(right+4*s,mid-2*s)});
            }
        }
        protected override bool ProcessCmdKey(ref Message msg,Keys data){
            if(data==Keys.Right||data==Keys.Left){
                Choose((SelectedIndex+(data==Keys.Left?-1:1)+options.Length)%options.Length);
                return true;
            }
            if(data==(Keys.Alt|Keys.Down)){PerformClick();return true;}
            return base.ProcessCmdKey(ref msg,data);
        }
    }
    private Choice Selection(Form dialog,string text,int x,int y,int w,string selected,params string[] list){
        Field(dialog,text,x,y,w);
        var button=new Choice(text,selected,list,F(14));
        button.SetBounds(N(x),N(y+30),N(w),N(38));dialog.Controls.Add(button);return button;
    }
    private TextBox PathBox(Form dialog,string label,int y,string text,bool byBuild){
        Field(dialog,label,32,y,568);
        var box=new TextBox{Text=text,Font=F(15),BackColor=Color.FromArgb(35,35,35),ForeColor=white,
             AccessibleName=label,BorderStyle=BorderStyle.FixedSingle,ReadOnly=true};
        box.SetBounds(N(32),N(y+32),N(450),N(28));
        dialog.Controls.Add(box);
        var key=new Key("Browse",(s,e)=>{
            using(var where=new FolderBrowserDialog()){
                where.Description=byBuild?"Choose a local data drive or folder. This creates a separate nu_ OS folder for this build.":"Choose a trusted Android SDK folder containing emulator and platform-tools.";
                where.ShowNewFolderButton=byBuild;
                if(Directory.Exists(box.Text))where.SelectedPath=box.Text;
                if(where.ShowDialog(dialog)==DialogResult.OK){
                    string target=where.SelectedPath;
                    if(byBuild)target=Path.Combine(target,"nu_ OS",phone.manifest.build);
                    box.Text=target;
                    box.SelectionStart=box.Text.Length;box.ScrollToCaret();
                }
            }
        }){outline=true,Font=F(13)};
        key.SetBounds(N(498),N(y+26),N(104),N(36));dialog.Controls.Add(key);
        return box;
    }
    internal Form SettingsDialog(){
        var dialog=new Form{Text="nu_ OS   /   Settings",FormBorderStyle=FormBorderStyle.FixedDialog,StartPosition=FormStartPosition.CenterParent,
            ClientSize=new Size(N(635),N(498)),MinimizeBox=false,MaximizeBox=false,ShowInTaskbar=false,BackColor=BackColor,Icon=Icon,AutoScaleMode=AutoScaleMode.None};
            Field(dialog,"Phone settings",32,22,510,20);
            var sdk=PathBox(dialog,"Android SDK",65,phone.sdk,false);
            var data=PathBox(dialog,"Phone data   /   "+Phone.Free(phone.folder)+" GiB free"+(phone.Cached?"   /   Full copy":phone.HasRuntime?"   /   Phone cache":phone.HasCore?"   /   Startup cache":""),148,phone.folder,true);
            var gfx=Selection(dialog,"Graphics",32,239,239,phone.graphics=="host"?L[7]:L[8],L[7],L[8]);
            var ram=Selection(dialog,"Memory",290,239,145,(phone.memory/1024)+" GiB","4 GiB","5 GiB","6 GiB");
            var storage=Selection(dialog,"Storage",453,239,149,phone.disk+" GiB","6 GiB","8 GiB","10 GiB","12 GiB","16 GiB","24 GiB","32 GiB");
            storage.Enabled=!phone.Existing;
            data.TextChanged+=(s,e)=>storage.Enabled=!String.Equals(data.Text,phone.folder,StringComparison.OrdinalIgnoreCase)||!phone.Existing;
            var sound=new CheckBox{Checked=!phone.silent,Text="Play sound",UseCompatibleTextRendering=true,ForeColor=white,Font=F(14),FlatStyle=FlatStyle.Flat};
            sound.SetBounds(N(32),N(317),N(210),N(32));dialog.Controls.Add(sound);
            Field(dialog,"Camera, microphone and passive GPS are off.",32,359,573,13);
            Field(dialog,"A new data location starts a separate phone.",32,380,573,13);
            var apply=new Key("Save",(s,e)=>{
                if(!Phone.SdkReady(sdk.Text)){MessageBox.Show(dialog,"Select the Android SDK folder with Emulator and Platform-Tools installed.","Android SDK");return;}
                string prevSdk=phone.sdk,prevFolder=phone.folder,prevGpu=phone.graphics;
                bool prevMute=phone.silent;
                int prevMemory=phone.memory,prevDisk=phone.disk;
                phone.sdk=sdk.Text;phone.folder=data.Text;phone.graphics=gfx.SelectedIndex==0?"host":"swangle";
                phone.silent=!sound.Checked;phone.memory=1024*(ram.SelectedIndex+4);
                phone.disk=int.Parse(storage.Text.Split(' ')[0]);
                try{phone.Save();dialog.DialogResult=DialogResult.OK;}
                catch(Exception ex){
                    phone.sdk=prevSdk;phone.folder=prevFolder;phone.graphics=prevGpu;
                    phone.silent=prevMute;phone.memory=prevMemory;phone.disk=prevDisk;
                    MessageBox.Show(dialog,ex.Message,"Settings");
                }
            }){primary=true,Font=F(15)};
            apply.SetBounds(N(448),N(428),N(154),N(46));dialog.Controls.Add(apply);dialog.AcceptButton=apply;
            var cancel=new Key("Cancel",(s,e)=>dialog.DialogResult=DialogResult.Cancel){outline=true,Font=F(14)};
            cancel.SetBounds(N(316),N(428),N(117),N(46));dialog.Controls.Add(cancel);dialog.CancelButton=cancel;
        return dialog;
    }
    private void Options(){
        if(running)return;
        using(var dialog=SettingsDialog()){
            if(dialog.ShowDialog(this)==DialogResult.OK){status="Settings saved. They apply the next time you start.";percent=0;Invalidate();}
        }
    }
 }
}
