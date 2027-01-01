// SPDX-License-Identifier: GPL-3.0-or-later
// Android Emulator host bridge. No USB enumeration, device image writes or package installs.
using System;
using System.IO;
using System.Collections.Generic;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Net;
using System.Net.Sockets;
using System.Linq;
using System.Web.Script.Serialization;
using System.Reflection;
using System.Globalization;
using System.Security.AccessControl;
using System.Security.Principal;

namespace NuPhone {
 public sealed class Asset {
    public string path { get; set; }
    public long size { get; set; }
    public string digest { get; set; }
 }
 public sealed class Region {
    public long offset { get; set; }
    public long length { get; set; }
    public bool critical { get; set; }
    public string digest { get; set; }
    public string name { get; set; }
 }
 public sealed class Edition {
    public string build { get; set; }
    public PagePlan plan {get;set;}
    public string[] storagePolicy {get;set;}
    public string[] browserPolicy { get; set; }
    public string[] labels { get; set; }
    public string[] apps { get; set; }
    public Dictionary<string,string[]> splits { get; set; }
    public string fingerprint { get; set; }
    public string digest { get; set; }
    public string previewRoot { get; set; }
    public string home { get; set; }
    public long imageSize { get; set; }
    public bool trial { get; set; }
    public Asset[] files { get; set; }
    public Region[] regions { get; set; }

    internal static Edition Load() {
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("Release"))
        using (var reader = new StreamReader(stream, Encoding.UTF8)) {
            return new JavaScriptSerializer().Deserialize<Edition>(reader.ReadToEnd());
        }
    }
 }
 internal sealed partial class Phone {
    public readonly Edition manifest = Edition.Load();
    private const long GiB = 1073741824L;
    private static readonly UTF8Encoding utf8 = new UTF8Encoding(false);
    public string folder, sdk, graphics = "host";
    public int memory, disk, serialSlot, record;
    public bool silent, hidden, saveChoice;
    public Action<string, int> progress = delegate(string s,int pct){};
    private int port;
    private string basePath, sessionLog;
    private string Name { get {return "Nu_Android17_"+(manifest.trial?"full2":"rcchoice")+"_"+serialSlot; } }
    private string Avd { get { return Path.Combine(folder,"avd"); } }
    private string Profile { get { return Path.Combine(Avd,Name+".avd"); } }
    private string Prefs { get { return Path.Combine(folder,"prefs"); } }
    private string Adb { get {return Path.Combine(sdk,"platform-tools","adb.exe");} }
    private string Emulator { get {return Path.Combine(sdk,"emulator","emulator.exe");} }
    private string Local { get { return Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData); } }
    private string ConfigFile { get { return Path.Combine(Local,"nu_ OS","Android",manifest.build+".json"); } }
    private string Prefix { get { return "-s emulator-"+port+" "; } }
    private static string Utc() {return DateTime.UtcNow.ToString("yyyyMMdd'T'HHmmssfff'Z'",CultureInfo.InvariantCulture);}
    private static void Require(bool good, string note) { if (!good) throw new InvalidOperationException(note); }
    private static bool Same(string a,string b) {return String.Equals(a,b,StringComparison.OrdinalIgnoreCase);}
    public static bool SdkReady(string p) {
        return !String.IsNullOrEmpty(p) && Path.IsPathRooted(p) && !p.StartsWith("\\") &&
            File.Exists(Path.Combine(p,"platform-tools","adb.exe")) && File.Exists(Path.Combine(p,"emulator","emulator.exe"));
    }
    private static string LocalPath(string p) {
        Require(!String.IsNullOrWhiteSpace(p) && Regex.IsMatch(p,@"^[A-Za-z]:[\\/]") && p.IndexOfAny(new char[]{'"','\r','\n','\0',','})<0 && p.Length<180,
                "Choose a short local folder path without quotes or commas.");
        p=Path.GetFullPath(p).TrimEnd('\\');
        Require(p.Length>3 && p.Substring(2).IndexOf(':')<0,"Choose a dedicated folder on this computer.");
        for (var dir=new DirectoryInfo(p);dir!=null;dir=dir.Parent) {
            if (dir.Exists) Require((dir.Attributes&FileAttributes.ReparsePoint)==0,"Choose a physical folder without links.");
        }
        return p;
    }
    private static void Ordinary(string path,long n) {
        var file=new FileInfo(path);
        Require(file.Exists && (file.Attributes&FileAttributes.ReparsePoint)==0 && (n<0 || file.Length==n),
                "Missing, linked or altered file  ·  "+file.Name);
    }
    private static void NewText(string path,string value) {
        using(var f=new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.None))
        using(var writer=new StreamWriter(f,utf8))writer.Write(value);
    }
    private static void EnsurePrivate(string path) {
        var before=LocalPath(path);
        if (!Directory.Exists(before)) {
            var drive=new DriveInfo(Path.GetPathRoot(before));
            if (drive.DriveFormat=="NTFS") {
                var sid=WindowsIdentity.GetCurrent().User;
                var acl=new DirectorySecurity();
                acl.SetAccessRuleProtection(true,false);
                acl.SetOwner(sid);
                acl.AddAccessRule(new FileSystemAccessRule(sid,FileSystemRights.FullControl,
                    InheritanceFlags.ContainerInherit|InheritanceFlags.ObjectInherit,PropagationFlags.None,AccessControlType.Allow));
                Directory.CreateDirectory(before,acl);
            } else Directory.CreateDirectory(before);
        }
        Require(Same(before,LocalPath(path)),"Profile location changed.");
    }
    public static long Free(string p) {
        try{return new DriveInfo(Path.GetPathRoot(p)).AvailableFreeSpace/GiB;}catch{return 0;}
    }
    public bool Existing { get { return File.Exists(Path.Combine(Profile,"config.ini")); } }
    public Phone(){
        basePath=Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
        memory=int.Parse(manifest.labels[12],CultureInfo.InvariantCulture);
        disk=int.Parse(manifest.labels[13],CultureInfo.InvariantCulture);
        string sub=WindowsIdentity.GetCurrent().User.Value;
        string data=Path.Combine(Local,"nu_ OS","Android",manifest.build);
        string other=Path.Combine(@"D:\","nu_ OS Data",sub,manifest.build);
        int extra=CanPrepare?RuntimeGiB:0;
        bool picked=false;
        foreach(string location in new[]{other,data}){
            foreach(int pad in new[]{extra,0}){
                foreach(int size in new[]{disk,12,10,8,6}){
                    if(!Fits(location,size+pad))continue;
                    data=location;disk=size;picked=true;break;
                }
                if(picked)break;
            }
            if(picked)break;
        }
        folder=data;
        string[] places={Environment.GetEnvironmentVariable("ANDROID_HOME"),Environment.GetEnvironmentVariable("ANDROID_SDK_ROOT"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),".cache","rv48-android-build","sdk"),
            Path.Combine(Local,"Android","Sdk")};
        sdk=places.FirstOrDefault(SdkReady)??"";
        try {
            if(File.Exists(ConfigFile)){
                Ordinary(ConfigFile,-1);
                var cfg=new FileInfo(ConfigFile);
                if(cfg.Length>4096)return;
                Dictionary<string,string> obj=new JavaScriptSerializer().Deserialize<Dictionary<string,string>>(File.ReadAllText(ConfigFile));
                string dir=LocalPath(obj["profile"]);
                folder=dir;
                if(obj.ContainsKey("sdk")&&SdkReady(obj["sdk"]))sdk=LocalPath(obj["sdk"]);
                if(obj["graphics"]=="swangle")graphics="swangle";
                silent=obj["sound"]=="off";
                memory=ParseChoice(obj["memory"],new int[]{4096,5120,6144});
                disk=ParseChoice(obj["disk"],new int[]{6,8,10,12,16,24,32});
            }
        } catch { }
    }
    public static int ParseChoice(string val,int[] allowed) {
        int n;
        Require(int.TryParse(val,out n)&&allowed.Contains(n),"Use a listed configuration value.");
        return n;
    }
    public void Save() {
        if(!saveChoice)return;
        folder=LocalPath(folder);sdk=LocalPath(sdk);
        Require(Suitable(folder),"Choose an internal NTFS data drive.");
        EnsurePrivate(Path.GetDirectoryName(ConfigFile));
        var payload=new Dictionary<string,string>{{"profile",folder},{"sdk",sdk},{"graphics",graphics},{"sound",silent?"off":"on"},{"memory",memory.ToString()},{"disk",disk.ToString()}};
        string tmp=ConfigFile+"."+Utc()+".tmp";
        NewText(tmp,new JavaScriptSerializer().Serialize(payload));
        if(File.Exists(ConfigFile)){
            Ordinary(ConfigFile,-1);
            File.Replace(tmp,ConfigFile,null);
        } else File.Move(tmp,ConfigFile);
    }
    private void Tell(string s,int value=0) {
        if(sessionLog!=null)File.AppendAllText(sessionLog,Utc()+"  "+s+Environment.NewLine,utf8);
        progress(s,value);
    }
    private static string Hex(byte[] data){return BitConverter.ToString(data).Replace("-","").ToLowerInvariant();}
    public void CheckFiles(bool all){
        CheckFilesAt(Images,all,false);
        if(all&&HasRuntime){
            Tell("Verifying local Android and app files…",99);
            BootFiles(RuntimeImage,false);CheckRuntime(RuntimeImage,RuntimeHeader(RuntimeMap()));
            Tell("All system files and the phone cache match this build.",100);
        }
        if(all&&HasCore){
            Tell("Verifying startup cache…",99);
            BootFiles(CoreImage,false);CheckCore(CoreImage,CoreHeader());
            Tell("All system files and startup data match this build.",100);
        }
    }
    private void CheckFilesAt(string source,bool all,bool copy){
        string dir=LocalPath(source);
        Require(Directory.Exists(dir),"Keep the system folder beside the launcher.");
        CheckSet(dir);
        byte[] chunk=new byte[4*1024*1024];
        long scanned=0;
        var last=Stopwatch.StartNew();
        string image=Path.Combine(dir,"system.img");
        Ordinary(image,manifest.imageSize);
        foreach (var a in manifest.files) {
            string path=Path.GetFullPath(Path.Combine(dir,a.path));
            Require(path.StartsWith(dir+"\\",StringComparison.OrdinalIgnoreCase),"Invalid system file.");
            Ordinary(path,a.size);
            if(!all && (a.path.EndsWith(".txt")||a.path.StartsWith("data/")))continue;
            using(var str=File.OpenRead(path))
            using(var sha=SHA256.Create())Require(Hex(sha.ComputeHash(str))==a.digest,"Check failed  ·  "+a.path);
        }
        using(var file=new FileStream(image,FileMode.Open,FileAccess.Read,FileShare.Read,1024*1024,FileOptions.SequentialScan)){
            foreach(var region in manifest.regions) {
                if(!all && !region.critical)continue;
                file.Position=region.offset;
                long left=region.length;
                using(var sha=SHA256.Create()){
                    while(left>0) {
                        int n=file.Read(chunk,0,(int)Math.Min(left,chunk.Length));
                        Require(n>0,"Incomplete phone image.");
                        sha.TransformBlock(chunk,0,n,null,0);
                        left-=n;scanned+=n;
                        if(last.ElapsedMilliseconds>1800){
                            int value=(int)(scanned*100L/manifest.imageSize);
                            Tell("Checking "+region.name+"   ·   "+value+"%",copy?49+value/2:value);last.Restart();
                        }
                    }
                    sha.TransformFinalBlock(new byte[0],0,0);
                    Require(Hex(sha.Hash)==region.digest,"Integrity check failed  ·  "+region.name);
                }
            }
        }
        if(all)Require(scanned==manifest.imageSize,"Partition map incomplete.");
        Tell(all?"All system files match this build.":"Boot files and partition map checked.",all?100:10);
    }
    private static bool FreePort(int n){
        var service=new TcpListener(IPAddress.Loopback,n);
        try{service.ExclusiveAddressUse=true;service.Start();return true;}catch(SocketException){return false;}finally{service.Stop();}
    }
    private void Configure() {
        folder=LocalPath(folder);
        Require(!folder.StartsWith(Original,StringComparison.OrdinalIgnoreCase),"Choose a separate data folder.");
        Require(Suitable(folder),"Choose an available internal NTFS data drive in Settings.");
        EnsurePrivate(folder);
        Require(serialSlot>=0&&serialSlot<3,"Invalid profile.");
        EnsurePrivate(Path.Combine(folder,"logs"));
        sessionLog=Path.Combine(folder,"logs",Name+"-"+Utc()+".txt");
        NewText(sessionLog,"nu_ OS  "+manifest.build+"  /  "+Name+Environment.NewLine);
    }
    private void Host(){
        Require(SdkReady(sdk),"Choose the Android SDK folder in Settings. It needs Emulator and Platform-Tools.");
        sdk=LocalPath(sdk);
        Ordinary(Adb,-1); Ordinary(Emulator,-1);
        EnsurePrivate(Avd);EnsurePrivate(Prefs);EnsurePrivate(Path.Combine(folder,"host"));
        EnsurePrivate(Path.Combine(folder,"temp"));
    }
    private ProcessStartInfo Command(string name,string arguments,bool collect) {
        var pi=new ProcessStartInfo(name,arguments);
        pi.WorkingDirectory=folder;
        pi.UseShellExecute=false;
        pi.RedirectStandardOutput=collect;
        pi.RedirectStandardError=collect;
        pi.CreateNoWindow=true;
        foreach(string varName in new[]{"ANDROID_EMULATOR_FEATURES","ANDROID_SERIAL","ADB_SERVER_SOCKET","ANDROID_ADB_SERVER_PORT","ANDROID_ADB_SERVER_ADDRESS","ANDROID_EMULATOR_USE_SYSTEM_LIBS","ANDROID_AVD_HOME","ANDROID_PRODUCT_OUT","ANDROID_BUILD_TOP","ANDROID_LOG_TAGS","ANDROID_EMULATOR_HOME","ANDROID_USER_HOME","ANDROID_HOME","ANDROID_SDK_ROOT","ANDROID_SDK_HOME","ANDROID_PREFS_ROOT","ANDROID_EMULATOR_LAUNCHER_DIR","ANDROID_EMULATOR_HYPERVISOR_DRIVER","ANDROID_EMULATOR_PORT","ANDROID_EMULATOR_USE_SYSTEM_LIBS"})
            pi.EnvironmentVariables.Remove(varName);
        pi.EnvironmentVariables["ANDROID_HOME"]=sdk;
        pi.EnvironmentVariables["ANDROID_SDK_ROOT"]=sdk;
        pi.EnvironmentVariables["ANDROID_AVD_HOME"]=Avd;
        pi.EnvironmentVariables["ANDROID_EMULATOR_HOME"]=Path.Combine(folder,"host");
        pi.EnvironmentVariables["ANDROID_USER_HOME"]=Path.Combine(folder,"host");
        pi.EnvironmentVariables["ANDROID_SDK_HOME"]=Prefs;
        pi.EnvironmentVariables["ANDROID_PREFS_ROOT"]=Prefs;
        pi.EnvironmentVariables["ANDROID_EMULATOR_DISABLE_CRASH_REPORTS"]="1";
        pi.EnvironmentVariables["TMP"]=pi.EnvironmentVariables["TEMP"]=Path.Combine(folder,"temp");
        return pi;
    }
    private string Run(string exe,string args,int timeout=22000) {
        using(var tool=new Process()) {
            tool.StartInfo=Command(exe,args,true);
            var output=new StringBuilder();
            tool.OutputDataReceived+=delegate(object src,DataReceivedEventArgs entry){if(entry.Data!=null) lock(output)output.AppendLine(entry.Data);};
            tool.ErrorDataReceived+=delegate(object src,DataReceivedEventArgs entry){};
            tool.Start();tool.BeginOutputReadLine();tool.BeginErrorReadLine();
            if(!tool.WaitForExit(timeout)){
                try{tool.Kill();}catch(InvalidOperationException){}
                return "";
            }
            tool.WaitForExit();
            if(tool.ExitCode!=0)return "";
            return output.ToString().Trim().Replace("\r","");
        }
    }
    private string A(string command,int timeout=22000){return Run(Adb,Prefix+command,timeout);}
 }
}
