// nu_ OS Windows VM launcher. SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Diagnostics;
using System.Text;
using System.Linq;
using System.Security.Cryptography;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Threading;
using System.Web.Script.Serialization;

namespace NuMachine {
    internal enum Mode { Live, Install, Boot, Recovery }
    internal sealed class Engine {
        public readonly string Root=AppDomain.CurrentDomain.BaseDirectory;
        public readonly string Data=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"nu_ OS","Virtual machines","2.0-rc4");
        public string Edition="Open";
        public Mode Action=Mode.Live;
        public bool Secure=true,Network,Software,Sound;
        public Action<string> Status=delegate {};
        public bool Whpx=Detect();
        public bool UseFast { get {return Whpx&&!Secure&&!Software;} }
        public string Folder {get {return Path.Combine(Data,Edition);} }
        public string Disk {get {return Path.Combine(Folder,"Machine.qcow2");} }
        public string Prefs {get {return Path.Combine(Folder,"firmware.txt");} }
        public bool Exists {get {return File.Exists(Disk);} }
        public string Image {get{return @"images\nu_OS_2.0-rc4_"+Edition+"_amd64.iso";} }
        public string Qemu {get{return Path.Combine(Root,@"runtime\qemu");} }
        public string Firmware {get{return Path.Combine(Root,@"runtime\firmware");} }
        [DllImport("WinHvPlatform.dll")]
        static extern int WHvGetCapability(int type,out int value,int size,out int bytes);
        [DllImport("kernel32.dll")]
        [return: MarshalAs(UnmanagedType.Bool)]
        static extern bool IsProcessorFeaturePresent(uint feature);
        const uint PF_SSE4_2_INSTRUCTIONS_AVAILABLE=38;
        static bool Detect() {
            try { int x,len; return IsProcessorFeaturePresent(PF_SSE4_2_INSTRUCTIONS_AVAILABLE) && WHvGetCapability(0,out x,4,out len)==0 && x!=0; }
            catch (Exception) { return false; }
        }
        public static string Digest(string file) {
            using (var stream=new FileStream(file,FileMode.Open,FileAccess.Read,FileShare.Read,1024*1024,FileOptions.SequentialScan))
            using (var sha=SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-","").ToLowerInvariant();
        }
        static void ValidateNode(string path) {
            if ((File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)
                throw new IOException("For safety, use a local folder without links. Check "+path);
        }
        static void ValidateTree(string folder,HashSet<string> expected) {
            ValidateNode(folder);
            foreach(string path in Directory.EnumerateFileSystemEntries(folder)){
                ValidateNode(path);
                if(Directory.Exists(path)){
                    if(!expected.Any(x=>x.StartsWith(path+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)))
                        throw new IOException("Unexpected runtime directory. Restore a clean copy of this release.");
                    ValidateTree(path,expected);
                } else if(!expected.Contains(path)){
                    throw new IOException("Unexpected library or other file found in runtime folder. Restore a clean copy of this release.");
                }
            }
        }
        static bool ExternalStorage(object value) {
            var obj=value as Dictionary<string,object>;
            if(obj!=null){
                foreach(var pair in obj){
                    if(pair.Key=="backing-filename" || pair.Key=="full-backing-filename" || pair.Key=="data-file")return true;
                    if(ExternalStorage(pair.Value))return true;
                }
            }
            var list=value as System.Collections.IList;
            if(list!=null)foreach(var entry in list)if(ExternalStorage(entry))return true;
            return false;
        }
        public void Verify() {
            if(Edition!="Open" && Edition!="Hardware") throw new InvalidOperationException("Unknown edition");
            Status("Checking the VM runtime");
            ValidateNode(Path.Combine(Root,"runtime"));ValidateNode(Qemu);ValidateNode(Firmware);
            var known = new HashSet<string>(Trusted.Hashes.Keys.Where(k=>k.StartsWith("runtime\\")).Select(k=>Path.Combine(Root,k)),StringComparer.OrdinalIgnoreCase);
            ValidateTree(Path.Combine(Root,"runtime"),known);
            foreach (var e in Trusted.Hashes) {
                if (!e.Key.StartsWith("runtime\\")) continue;
                string path=Path.Combine(Root,e.Key);
                ValidateNode(path);
                if (Digest(path)!=e.Value) throw new IOException("File check failed for "+e.Key+". Restore it from a trusted copy.");

            }
            if (Action!=Mode.Boot) {
                Status("Verifying the "+Edition+" ISO");
                ValidateNode(Path.Combine(Root,"images"));
                string path=Path.Combine(Root,Image);
                ValidateNode(path);
                if (Digest(path)!=Trusted.Hashes[Image])
                    throw new IOException("Image verification failed. Restore the original ISO before starting.");
            }
        }
        public void ReadFirmware() {
            if(!Exists)return;
            if(!File.Exists(Prefs))throw new IOException("The firmware record for this VM is missing. Restore firmware.txt and UEFI.fd from your VM backup.");
            ValidateNode(Prefs);
            string s=File.ReadAllText(Prefs).Trim();
            if(s!="UEFI" && s!="Secure")throw new IOException("Unknown firmware type in VM folder.");
            Secure=s=="Secure";
        }
        static string Arg(string val) {
            if(val.Contains("\"") || val.Contains("\0")) throw new IOException("Invalid filename");
            return "\""+val+"\"";
        }
        static string FileOpt(string path) {
            return path.Replace("\\","/").Replace(",",",,");
        }
        ProcessStartInfo Program(string file,string args) {
            var psi=new ProcessStartInfo(Path.Combine(Qemu,file),args);
            psi.WorkingDirectory=Qemu;
            psi.CreateNoWindow=true;
            psi.UseShellExecute=false;
            psi.RedirectStandardError=true;
            // Keep Windows paths the VM actually needs. Never pass unrelated application settings or credentials.
            psi.EnvironmentVariables.Clear();
            string windows=Environment.GetFolderPath(Environment.SpecialFolder.Windows);
            // Windows resolves its own cache paths during QEMU startup.
            // Otherwise it may create a literal %SystemDrive% below the verified runtime.
            psi.EnvironmentVariables["SystemDrive"]=Path.GetPathRoot(windows).TrimEnd('\\');
            psi.EnvironmentVariables["ProgramData"]=Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData);
            psi.EnvironmentVariables["SystemRoot"]=windows;
            psi.EnvironmentVariables["WINDIR"]=windows;
            psi.EnvironmentVariables["PATH"]=Environment.SystemDirectory+";"+windows;
            psi.EnvironmentVariables["TEMP"]=Path.GetTempPath();
            psi.EnvironmentVariables["TMP"]=Path.GetTempPath();
            psi.EnvironmentVariables["LOCALAPPDATA"]=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            psi.EnvironmentVariables["APPDATA"]=Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
            psi.EnvironmentVariables["USERPROFILE"]=Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            return psi;
        }
        string ImageTool(string args) {
            var psi=Program("qemu-img.exe",args);
            psi.RedirectStandardOutput=true;
            using (var p=Process.Start(psi)){
                var err=p.StandardError.ReadToEndAsync();
                string answer=p.StandardOutput.ReadToEnd();
                p.WaitForExit();
                if (p.ExitCode!=0) throw new IOException(err.Result.Trim());
                return answer;
            }
        }
        void CreateDisk() {
            if(Exists || File.Exists(Prefs))throw new IOException("A machine already exists. Your disk has been preserved. Choose Start installed, or back up and move the machine folder first.");
            string pending=Path.Combine(Folder,"new-"+Guid.NewGuid().ToString("N")+".qcow2");
            ImageTool("create -f qcow2 "+Arg(pending)+" 48G");
            File.Move(pending,Disk);
            File.WriteAllText(Prefs,Secure?"Secure":"UEFI");
        }
        void CheckDisk() {
            if(!Exists)throw new IOException("Install a virtual machine first.");
            ValidateNode(Disk);
            var info=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(ImageTool("info -f qcow2 --output=json "+Arg(Disk)));
            if(ExternalStorage(info) ||
                Convert.ToInt64(info["virtual-size"])!=48L*1024*1024*1024)
                throw new IOException("This is not a standalone nu_ OS 48 GiB virtual disk. No disk has been attached.");
        }
        List<string> Options(string vars) {
            string code=Path.Combine(Firmware,Secure?"OVMF_CODE_4M.secboot.fd":"OVMF_CODE_4M.fd");
            var args=new List<string>{"-name","nu_ OS    /    "+Edition+"    /    "+(Action==Mode.Live?"Live":Action==Mode.Boot?"Installed":Action==Mode.Recovery?"Recovery":"Installer"),
                "-L",Path.Combine(Qemu,"share"),"-no-user-config","-nodefaults","-no-reboot","-machine",Secure?"q35,smm=on":"q35","-accel",UseFast?"whpx":"tcg",
                "-m","4096","-smp","4","-rtc","base=utc",
                "-vga","none","-device","VGA,xres=1280,yres=800,vgamem_mb=32",
                "-device","qemu-xhci","-device","usb-tablet",
                "-nic",Network?"user,model=virtio-net-pci":"none","-monitor","none"};
            // The x86-64 Godot players need SSE4.2, absent from QEMU's default profile.
            args.AddRange(new[]{"-cpu",UseFast?"Nehalem":"max"});
            if (Sound) args.AddRange(new[]{"-audiodev","dsound,id=sound","-device","intel-hda","-device","hda-output,audiodev=sound"});
            if (Secure)args.AddRange(new[]{"-global","driver=cfi.pflash01,property=secure,value=on"});
            args.AddRange(new[]{"-drive","if=pflash,unit=0,format=raw,readonly=on,file="+FileOpt(code),
                                "-drive","if=pflash,unit=1,format=raw,file="+FileOpt(vars)});
            if(Action!=Mode.Boot)
                args.AddRange(new[]{"-drive","file="+FileOpt(Path.Combine(Root,Image))+",format=raw,media=cdrom,if=ide,index=2,readonly=on,id=livecd",
                                   "-boot","order=d"});
            else args.AddRange(new[]{"-boot","order=c"});
            if(Action!=Mode.Live)
                args.AddRange(new[]{"-drive","if=none,id=target,format=qcow2,file="+FileOpt(Disk)+",discard=unmap",
                                   "-device","virtio-blk-pci,drive=target,serial=NU-VIRTUAL-DISK"});
#if QA
            args.AddRange(new[]{"-display","none","-serial","file:"+FileOpt(Path.Combine(TraceFolder,"serial.log")),"-S","-qmp","tcp:127.0.0.1:"+TestPort});
#else
            args.AddRange(new[]{"-display","sdl,gl=off","-serial","none"});
#endif
            return args;
        }
#if QA
        public string TraceFolder;
        public int TestPort;
        public Engine(string trace,int port) {
            Data=Path.Combine(trace,"data"); TraceFolder=trace; TestPort=port;
        }
#endif
        public void Launch(){
            var current=new DirectoryInfo(Folder);
            while(current!=null && current.Parent!=null){
                if(current.Exists)ValidateNode(current.FullName);
                current=current.Parent;
            }
            Directory.CreateDirectory(Folder);ValidateNode(Data);ValidateNode(Folder);
            foreach(var name in new[]{"running.lock","last-qemu.log","firmware.txt","UEFI.fd","Machine.qcow2"}){
                string check=Path.Combine(Folder,name);
                if(File.Exists(check))ValidateNode(check);
            }
            // A saved BootOrder can outrank the optical boot hint in OVMF.
            // Use clean temporary variables for live and repair sessions.
            bool temporary=Action==Mode.Live || Action==Mode.Recovery;
            string vars=Path.Combine(Folder,temporary?"Session-"+Guid.NewGuid().ToString("N")+".fd":"UEFI.fd");
            using(var guard=new FileStream(Path.Combine(Folder,"running.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)){
                if(Action==Mode.Boot || Action==Mode.Recovery){
                    bool desired=Secure;
                    ReadFirmware();
                    if(desired!=Secure)throw new IOException("The firmware setting changed during startup. Check your VM folder.");
                    CheckDisk();
                    if(Action==Mode.Boot){
                        ValidateNode(vars);
                        if(new FileInfo(vars).Length!=new FileInfo(Path.Combine(Firmware,"OVMF_VARS_4M.fd")).Length)
                            throw new IOException("Unexpected UEFI settings size. Restore UEFI.fd from your VM backup.");
                    }
                }
                if(Action!=Mode.Boot){
                    if(Action==Mode.Install && (Exists||File.Exists(vars)||File.Exists(Prefs)))
                        throw new IOException("There is already a VM for this edition. The existing files have been preserved.");
                    File.Copy(Path.Combine(Firmware,Secure?"OVMF_VARS_4M.ms.fd":"OVMF_VARS_4M.fd"),vars,false);
                    if(Action==Mode.Install){CreateDisk();CheckDisk();}
                }
                try {
                    string cmd=string.Join(" ", Options(vars).Select(Arg));
                    Status("Starting QEMU");
                    using(var process=Process.Start(Program("qemu-system-x86_64.exe",cmd))) {
                        var stderr=process.StandardError.ReadToEndAsync();
                        Status("Running in QEMU");
                        process.WaitForExit();
                        string error=stderr.Result.Trim();
                        if(error.Length>0)File.WriteAllText(Path.Combine(Folder,"last-qemu.log"),error);
                        if(process.ExitCode!=0)
                            throw new IOException("QEMU stopped. "+(error.Length>420?error.Substring(error.Length-420):error));
                    }
                } finally {
                    if(temporary && File.Exists(vars)) File.Delete(vars);
                }
            }
        }
    }
}
