// nu_ OS Windows VM launcher. SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Text;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Diagnostics;
using System.Threading.Tasks;

[assembly: AssemblyTitle("nu_ OS for Windows virtual machines")]
[assembly: AssemblyProduct("nu_ OS")]
[assembly: AssemblyVersion("2.0.0.4")]
[assembly: AssemblyInformationalVersion("2.0 RC4")]
namespace NuMachine {
    internal class Option:CheckBox {
        protected override void OnPaint(PaintEventArgs e) {
            var g=e.Graphics;
            g.Clear(BackColor);
            g.SmoothingMode=SmoothingMode.AntiAlias;
            int y=(Height-15)/2;
            using(var outline=new Pen(Window.Gray(Enabled?210:132),1.2f))
            using(var path=Window.Round(new Rectangle(1,y,15,15),3)){
                if(Checked)g.FillPath(Brushes.White,path);
                g.DrawPath(outline,path);
            }
            if(Checked)using(var mark=new Pen(Color.Black,2f))
                g.DrawLines(mark,new[]{new Point(4,y+7),new Point(7,y+11),new Point(14,y+4)});
            Window.LabelText(g,Text,24,5,15,Window.Gray(Enabled?241:165),false,Width-25);
            if(Focused && ShowFocusCues)ControlPaint.DrawFocusRectangle(g,new Rectangle(20,1,Width-21,Height-2),Color.White,BackColor);
        }
    }

    internal class PanelChoice:Button {
        public bool Selected;
        public string Sub;
        private bool hot;
        public PanelChoice(string title,string sub) {
            SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer,true);
            Text=title; Sub=sub; Cursor=Cursors.Hand; AccessibleName=title; AccessibleDescription=sub;
            BackColor=Color.FromArgb(12,12,12); ForeColor=Color.White; FlatStyle=FlatStyle.Flat;FlatAppearance.BorderSize=0;
        }
        protected override void OnMouseEnter(EventArgs e){base.OnMouseEnter(e);hot=true;Invalidate();}
        protected override void OnMouseLeave(EventArgs e){base.OnMouseLeave(e);hot=false;Invalidate();}
        protected override void OnPaint(PaintEventArgs e) {
            Graphics g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;g.Clear(BackColor);
            Color fg=Enabled||Selected ? Color.White:Window.Gray(149);
            using(var path=Window.Round(new Rectangle(1,1,Width-3,Height-3),11))
            using(var brush=new SolidBrush(Window.Gray(Selected?32:hot&&Enabled?24:16)))
            using(var pen=new Pen(Window.Gray(Selected?245:hot&&Enabled?120:56),Selected?1.6f:1f)){
                g.FillPath(brush,path);g.DrawPath(pen,path);
            }
            Window.LabelText(g,Text,18,14,18,fg,true,Width-55);
            Window.LabelText(g,Sub,18,45,13,Enabled?Window.Gray(195):Window.Gray(115),false,Width-25);
            using(var p=new Pen(Selected?Color.White:Window.Gray(95),1.2f))
                g.DrawEllipse(p,Width-34,18,14,14);
            if(Selected)g.FillEllipse(Brushes.White,Width-31,21,8,8);
            if(Focused && ShowFocusCues)ControlPaint.DrawFocusRectangle(g,new Rectangle(5,5,Width-10,Height-10),Color.White,BackColor);
        }
    }

    internal class Window:Form {
        readonly Engine vm;
        Image backdrop;
        readonly PanelChoice[] modes=new PanelChoice[3];
        readonly Button open=new Button(),hardware=new Button(),go=new Button(),folder=new Button();
        readonly CheckBox secure=new Option(),net=new Option(),software=new Option(),audio=new Option();
        readonly Label description=new Label(),status=new Label();
        readonly ToolTip hint=new ToolTip();
        bool busy,changing;
        public static Color Gray(int value){return Color.FromArgb(value,value,value);}
        public static GraphicsPath Round(Rectangle r,int radius) {
            var p=new GraphicsPath();
            int d=radius*2;p.AddArc(r.Left,r.Top,d,d,180,90);p.AddArc(r.Right-d,r.Top,d,d,270,90);
            p.AddArc(r.Right-d,r.Bottom-d,d,d,0,90);p.AddArc(r.Left,r.Bottom-d,d,d,90,90);p.CloseFigure();return p;
        }
        static Font Typeface(float size,bool bold=false) {return Program.Mono.Create(size,bold);}
        public static void LabelText(Graphics g,string text,int x,int y,int size,Color color,bool bold,int maxWidth) {
            using(var font=Typeface(size,bold)) {
                TextRenderer.DrawText(g,text,font,new Rectangle(x,y,maxWidth,(int)(size*1.6)),color,TextFormatFlags.NoPadding|TextFormatFlags.SingleLine|TextFormatFlags.NoPrefix|TextFormatFlags.EndEllipsis);
            }
        }
        void AddButton(Button b,string text,Rectangle r,EventHandler click){
            b.Text=text;b.AccessibleName=text;b.Bounds=r;b.Font=Typeface(15,true);b.Cursor=Cursors.Hand;b.FlatStyle=FlatStyle.Flat;
            b.BackColor=Gray(20);b.ForeColor=Color.White;b.FlatAppearance.BorderColor=Gray(64);b.Click+=click;
            Controls.Add(b);
        }
        void Check(CheckBox box,string title, string tip,int x,int w) {
            box.Text=title;box.Font=Typeface(15);box.ForeColor=Gray(230);box.BackColor=Gray(12);
            box.Bounds=new Rectangle(x,459,w,32);box.FlatStyle=FlatStyle.Flat;box.Cursor=Cursors.Hand;
            box.CheckedChanged+=delegate{if(!changing)RefreshState();};
            hint.SetToolTip(box,tip);box.AccessibleDescription=tip;Controls.Add(box);
        }
        public Window(Engine engine) {
            vm=engine;Text="nu_ OS   /   Windows virtual machine";Icon=System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            StartPosition=FormStartPosition.CenterScreen;AutoScaleMode=AutoScaleMode.None;FormBorderStyle=FormBorderStyle.FixedSingle;
            MaximizeBox=false;DoubleBuffered=true;BackColor=Gray(12);ForeColor=Color.White;Font=Typeface(15);ClientSize=new Size(1000,620);
            using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("wall.png"))
            using(var image=Image.FromStream(s))backdrop=new Bitmap(image);
            AddButton(open,"Open",new Rectangle(42,164,103,34),delegate{Choose("Open");});
            AddButton(hardware,"Hardware",new Rectangle(148,164,116,34),delegate{Choose("Hardware");});
            hint.SetToolTip(open,"Debian main and the nu_ workspace. Recommended for virtual machines.");
            hint.SetToolTip(hardware,"Adds Debian non-free device firmware for physical computers.");
            modes[0]=new PanelChoice("Try live","Try the ISO in temporary storage");
            modes[1]=new PanelChoice("Install in a VM","Create a 48 GiB virtual disk");
            modes[2]=new PanelChoice("Start installed","Boot from your saved disk");
            for(int i=0;i<3;i++){
                var m=modes[i];int index=i;
                m.Bounds=new Rectangle(42+i*310,282,296,84);
                m.Click+=delegate{vm.Action=index==1&&vm.Exists?Mode.Recovery:(Mode)index;RefreshState();};Controls.Add(m);
            }
            description.SetBounds(44,380,912,48);description.ForeColor=Gray(208);description.Font=Typeface(15);
            description.UseMnemonic=false;Controls.Add(description);
            Check(secure,"Secure Boot","Microsoft-enrolled UEFI with software emulation. Startup can take several minutes.",44,172);
            Check(software,"Software emulation","Use QEMU TCG for compatibility when the Windows hypervisor is unavailable.",227,215);
            Check(net,"Internet access","Adds a virtual network adapter using NAT. No incoming port forwarding.",468,169);
            Check(audio,"Speaker output","Emulates a sound card for playback only. No microphone is attached.",668,200);
            status.SetBounds(44,548,464,48);status.ForeColor=Gray(210);status.Font=Typeface(14);status.TextAlign=ContentAlignment.MiddleLeft;
            status.UseMnemonic=false;Controls.Add(status);
            AddButton(folder,"VM folder",new Rectangle(520,549,142,46),delegate{
                try {if(Directory.Exists(vm.Folder))Process.Start("explorer.exe","\""+vm.Folder+"\"");}
                catch(Exception e){MessageBox.Show(this,e.Message,"VM folder");}
            });
            AddButton(go,"Start live session",new Rectangle(670,549,287,46),delegate{Run();});
            go.BackColor=Color.White;go.ForeColor=Color.Black;go.FlatAppearance.MouseOverBackColor=Gray(208);go.FlatAppearance.MouseDownBackColor=Gray(170);
            go.Font=Typeface(17,true);
            AcceptButton=go;
            FormClosing+=delegate(object sender,FormClosingEventArgs e) {
                if(busy && e.CloseReason==CloseReason.UserClosing) {e.Cancel=true;MessageBox.Show(this,"Shut down the guest from System → Power first. This protects your virtual disk.","VM is running");}
            };
            Choose(File.Exists(Path.Combine(vm.Root,vm.Image))?"Open":"Hardware");
            vm.Status=UpdateStatus;
        }
        protected override void OnPaint(PaintEventArgs e){
            base.OnPaint(e);var g=e.Graphics;g.InterpolationMode=InterpolationMode.HighQualityBicubic;
            g.DrawImage(backdrop,new Rectangle(0,0,1000,228),0,146,1600,365,GraphicsUnit.Pixel);
            using(var b=new LinearGradientBrush(new Rectangle(0,0,1000,228),Color.FromArgb(205,0,0,0),Color.FromArgb(30,0,0,0),0f))
                g.FillRectangle(b,0,0,1000,228);
            LabelText(g,"nu_ OS",39,25,62,Color.White,true,385);
            LabelText(g,"Windows virtual machine",44,108,21,Gray(235),false,435);
            LabelText(g,"2.0 RC4  /  LINUX x86_64",738,22,14,Gray(216),true,258);
            LabelText(g,"CHOOSE A SESSION",44,246,14,Gray(200),true,220);
            LabelText(g,"4 cores    /    4 GiB RAM    /    UEFI",651,246,14,Gray(203),false,333);
            LabelText(g,"VIRTUAL HARDWARE",44,429,14,Gray(193),true,235);
            LabelText(g,vm.Secure?"Secure Boot uses software emulation. Allow several minutes for startup.":"No physical drives or shared folders are attached. Restarting the guest closes its window.",44,495,14,Gray(181),false,921);
            using(var p=new Pen(Gray(54))) {g.DrawLine(p,0,228,1000,228);g.DrawLine(p,0,532,1000,532);}
        }
        void Choose(string name) {
            vm.Edition=name;vm.Action=vm.Exists?Mode.Boot:Mode.Live;
            changing=true;
            secure.Checked=true;
            changing=false;
            RefreshState();
        }
        void RefreshState() {
            if(busy)return;
            changing=true;
            bool exists=vm.Exists;
            if((vm.Action==Mode.Install && exists)||((vm.Action==Mode.Boot||vm.Action==Mode.Recovery) && !exists))vm.Action=Mode.Live;
            bool medium=File.Exists(Path.Combine(vm.Root,vm.Image));
            if(!medium && exists)vm.Action=Mode.Boot;
            open.Enabled=File.Exists(Path.Combine(vm.Root,@"images\nu_OS_2.0-rc4_Open_amd64.iso"));
            hardware.Enabled=File.Exists(Path.Combine(vm.Root,@"images\nu_OS_2.0-rc4_Hardware_amd64.iso"));
            foreach(var b in new[]{open,hardware}){
                bool selected=b.Text==vm.Edition;b.ForeColor=selected?Color.Black:Color.White;b.BackColor=selected?Color.White:Gray(24);
            }
            modes[0].Enabled=modes[1].Enabled=medium;modes[2].Enabled=exists;
            modes[1].Text=modes[1].AccessibleName=exists?"Resume or repair":"Install in a VM";
            modes[1].Sub=modes[1].AccessibleDescription=exists?"Use the ISO and saved disk":"Create a 48 GiB virtual disk";
            for(int i=0;i<3;i++){modes[i].Selected=(vm.Action==Mode.Recovery?1:(int)vm.Action)==i;modes[i].Invalidate();}
            secure.Enabled=vm.Action!=Mode.Boot && vm.Action!=Mode.Recovery;
            if(!secure.Enabled && File.Exists(vm.Prefs)) {
                try {secure.Checked=File.ReadAllText(vm.Prefs).Trim()=="Secure";} catch(IOException){}
            }
            bool justUnlocked=vm.Secure&&!secure.Checked;
            vm.Secure=secure.Checked;
            software.Enabled=vm.Whpx&&!vm.Secure;
            if(!software.Enabled)software.Checked=true;
            else if(justUnlocked)software.Checked=false;
            vm.Software=software.Checked;net.Enabled=audio.Enabled=true;
            vm.Network=net.Checked;vm.Sound=audio.Checked;
            folder.Enabled=true;folder.Visible=Directory.Exists(vm.Folder);go.Enabled=medium||exists;
            open.Visible=hardware.Visible=true;
            description.Text=vm.Action==Mode.Live?"Explore the workspace and Studio. Files created in the live session disappear at shutdown.":vm.Action==Mode.Install?
                "Choose Install nu_ OS in the guest. Select Encrypt system and keep the passphrase safe. After restart, choose Start installed.":
                vm.Action==Mode.Recovery?"Start the installer again or use live tools on your saved VM. Back up the VM folder first. Erasing this disk removes your previous installation.":
                "Sign in with the account you created in the installer. Your files stay on the virtual disk. Back up the VM folder while the machine is off.";
            go.Text=vm.Action==Mode.Live?"Start live session":vm.Action==Mode.Install?"Create VM and start":vm.Action==Mode.Recovery?"Boot recovery ISO":"Start installed VM";
            status.Text="QEMU 11.2    /    "+(vm.UseFast?"Windows Hypervisor":"Software emulation")+"    /    "+(vm.Network?"NAT":"Offline");
            changing=false;Invalidate();
        }
        void UpdateStatus(string value) {
            if(IsDisposed)return;
            if(InvokeRequired) {BeginInvoke((Action<string>)UpdateStatus,value);return;}
            status.Text=value;
            go.Text=value.StartsWith("Running")?"Virtual machine running":"Starting virtual machine";
#if QA
            SaveState(value.StartsWith("Checking")?"checking":value.StartsWith("Verifying")?"verifying":value.StartsWith("Starting")?"starting":"running");
#endif
        }
        void Block(){
            busy=true;
            open.Visible=vm.Edition=="Open";hardware.Visible=vm.Edition=="Hardware";folder.Visible=false;
            foreach(Control c in Controls)if(c is Button||c is CheckBox)c.Enabled=false;
            Invalidate();
        }
        async void Run() {
            if(busy)return;
            if(vm.Action==Mode.Install && !vm.Secure && MessageBox.Show(this,"Secure Boot is off. This machine will keep that setting. Return to enable Secure Boot, or continue with standard UEFI?","Standard UEFI",MessageBoxButtons.OKCancel,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.OK)return;
            if(vm.Action==Mode.Install && MessageBox.Show(this,"Create a new 48 GiB virtual disk for "+vm.Edition+"? It grows as you use it. The installer has no access to physical disks.\r\n\r\n"+vm.Disk,"Create a virtual machine",MessageBoxButtons.OKCancel,MessageBoxIcon.Information)!=DialogResult.OK)return;
            if(vm.Action==Mode.Recovery && MessageBox.Show(this,"Attach your existing "+vm.Edition+" disk to the live installer?\r\n\r\nChoosing Erase disk inside the guest will permanently remove that installation. Back up the powered-off VM folder first.","Use an existing virtual disk",MessageBoxButtons.OKCancel,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.OK)return;
            Block();
            try {await Task.Run(delegate {vm.Verify();vm.Launch();});}
            catch(Exception e){MessageBox.Show(this,e.Message,"Could not start nu_ OS",MessageBoxButtons.OK,MessageBoxIcon.Warning);}
            finally{busy=false;RefreshState();}
        }
#if QA
        protected override bool ShowWithoutActivation {get{return true;}}
        public void SaveState(string name) {
            using(var img=new Bitmap(Width,Height)){
                DrawToBitmap(img,new Rectangle(Point.Empty,img.Size));
                img.Save(Path.Combine(vm.TraceFolder,"launcher-"+name+".png"),ImageFormat.Png);
            }
            File.AppendAllText(Path.Combine(vm.TraceFolder,"launch.tsv"),name+"\t"+DateTime.UtcNow.ToString("o")+"\n");
        }
        public void CaptureSession(string edition,string mode,bool enforce) {
            // Create the actual controls and their handles without recording the host desktop.
            ShowInTaskbar=false;
            StartPosition=FormStartPosition.Manual;
            Location=new Point(-16000,-16000);
            Opacity=0;
            Show();
            Application.DoEvents();
            Choose(edition);
            vm.Action=(Mode)Enum.Parse(typeof(Mode),mode);
            secure.Checked=enforce;RefreshState();
            if(vm.Action.ToString()!=mode)throw new IOException("Wrong startup mode");
            if (Font.Name!="nu_ Mono" || Controls.Cast<Control>().Any(c=>c.Font.Name!="nu_ Mono"))
                throw new InvalidDataException("Incorrect launcher font");
            SaveState("ready");
            if(vm.TestPort==0)return;
            File.WriteAllText(Path.Combine(vm.TraceFolder,"machine.json"),new System.Web.Script.Serialization.JavaScriptSerializer().Serialize(
                new {accelerator=vm.UseFast?"whpx":"tcg",firmware=vm.Secure?"secure":"uefi",memory="4096",cpus="4",image=vm.Action==Mode.Boot?null:Path.GetFileName(vm.Image)}));
            Block();
            vm.Verify();
            vm.Launch();
        }
#endif
    }

    internal static class Program {
        [DllImport("kernel32.dll")]
        static extern bool SetDefaultDllDirectories(uint paths);
        internal static NuMono Mono;
        [STAThread] static int Main(string[] args) {
            SetDefaultDllDirectories(0x00000800);
            using(Mono=new NuMono())return Run(args);
        }
        static int Run(string[] args) {
            Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
#if QA
            if(args.Length!=5)return 2;
            try {
                using(var window=new Window(new Engine(args[0],int.Parse(args[1]))))
                    window.CaptureSession(args[2],args[3],args[4]=="secure");
            } catch(Exception e) {File.WriteAllText(Path.Combine(args[0],"launcher-error.txt"),e.ToString());return 1;}
#else
            using(var identity=System.Security.Principal.WindowsIdentity.GetCurrent()) {
                if(new System.Security.Principal.WindowsPrincipal(identity).IsInRole(System.Security.Principal.WindowsBuiltInRole.Administrator)){
                    MessageBox.Show("Open nu_ OS as a normal Windows user. Administrator privileges are unnecessary for this VM.","nu_ OS",MessageBoxButtons.OK,MessageBoxIcon.Warning);
                    return 1;
                }
            }
            Application.Run(new Window(new Engine()));
#endif
            return 0;
        }
    }
}
