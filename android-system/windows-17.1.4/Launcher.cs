// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Text;
using System.Linq;
using System.Collections.Generic;
using System.Threading;
using System.Diagnostics;
using System.Reflection;
using System.Security.Cryptography;
using System.Globalization;
using System.Windows.Forms;
using System.Text.RegularExpressions;

[assembly: AssemblyTitle("nu_ OS for Android Emulator")]
[assembly: AssemblyProduct("nu_ OS")]
[assembly: AssemblyCompany("Haru Studio")]
[assembly: AssemblyVersion("17.1.4.0")]
namespace NuPhone {
 internal sealed partial class Phone {
    private int PreferredPort { get {return 5572+serialSlot*2;} }
    private string Marker { get{return Path.Combine(folder,Name+".profile");} }
    private string DeviceIni {get{return Path.Combine(Avd,Name+".ini");} }
    private string ConfigIni {get{return Path.Combine(Profile,"config.ini");} }
    private string Setup {get{return Path.Combine(folder,Name+".started");} }
    private string PortFile {get{return Path.Combine(folder,Name+".port");} }
    private bool Vacant(int n){return FreePort(n)&&FreePort(n+1);}
    private void ChoosePort(bool opening) {
        port=PreferredPort;
        if(File.Exists(PortFile)){
            Ordinary(PortFile,-1);int v;
            Require(int.TryParse(File.ReadAllText(PortFile),out v)&&v%2==0&&v>=5554&&v<5682,"Unexpected emulator port.");
            port=v;
            if(Existing&&!Vacant(v))return;
        }
        if(!opening)return;
        if(!Vacant(port)){
            for(port=5586;port<5682;port+=2)if(Vacant(port))break;
            Require(port<5682,"No free local emulator port. Close an unused virtual phone.");
        }
    }
    private string StartConfig(){
        string[] labels=manifest.labels;
        string config=@"AvdId=@NAME@
avd.ini.displayname=nu_ OS · Android 17 · RC3
avd.ini.encoding=UTF-8
image.sysdir.1=@IMAGE@\
abi.type=x86_64
tag.id=default
tag.display=Default Android System Image
PlayStore.enabled=no
hw.cpu.arch=x86_64
hw.cpu.ncore=4
hw.ramSize=@MEM@M
hw.device.manufacturer=nu_
hw.device.name=pixel_6
hw.lcd.width=@WIDTH@
hw.lcd.height=@HEIGHT@
hw.lcd.density=@DENSITY@
hw.lcd.depth=32
hw.lcd.vsync=60
hw.keyboard=yes
hw.dPad=no
hw.mainKeys=no
hw.trackBall=no
hw.initialOrientation=portrait
hw.battery=yes
hw.audioInput=no
hw.audioOutput=yes
hw.gps=no
hw.gsmModem=yes
hw.camera.back=none
hw.camera.front=none
hw.sdCard=no
hw.gpu.enabled=yes
hw.gpu.mode=@GPU@
hw.screen=multi-touch
fastboot.forceColdBoot=yes
fastboot.forceFastBoot=no
disk.dataPartition.size=@DISK@G
disk.cachePartition=yes
disk.cachePartition.size=96M
disk.systemPartition.size=@SYSTEMSIZE@
disk.vendorPartition.size=0
showDeviceFrame=no
vm.heapSize=320M
skin.name=@WIDTH@x@HEIGHT@
skin.path=@WIDTH@x@HEIGHT@
hw.sensors.orientation=yes
hw.accelerometer=yes
hw.gyroscope=yes
";
        return config.Replace("\r","").Replace("@NAME@",Name).Replace("@MEM@",memory.ToString(CultureInfo.InvariantCulture))
          .Replace("@GPU@",graphics).Replace("@DISK@",disk.ToString(CultureInfo.InvariantCulture))
          .Replace("@WIDTH@",labels[9]).Replace("@HEIGHT@",labels[10]).Replace("@DENSITY@",labels[11])
          .Replace("@SYSTEMSIZE@",ActiveImages==null?"0":"20260m")
          .Replace("@IMAGE@",LocalPath(ActivePath));
    }
    private void SaveOwned(string path,string text) {
        if(!File.Exists(path)){NewText(path,text);return;}
        Ordinary(path,-1);
        if(File.ReadAllText(path)==text)return;
        string tmp=path+"."+Utc()+".tmp";
        NewText(tmp,text);
        File.Replace(tmp,path,null);
    }
    private void NewOrExisting() {
        string ident=manifest.build+"\n"+manifest.digest+"\n"+Name+"\n";
        string diskMsg="Choose an NTFS data folder with at least "+(disk+Reserve(folder))+" GiB free in Settings.";
        bool made=File.Exists(Marker);
        if(!made){
            Require(!Directory.Exists(Profile)&&!File.Exists(DeviceIni),"Existing phone data found. Choose a new, empty data location.");
            Require(new DriveInfo(Path.GetPathRoot(folder)).DriveFormat=="NTFS",diskMsg);
            Require(Fits(folder,disk),diskMsg);
            Require(!File.Exists(Setup)&&!File.Exists(FirstRun),"Choose a fresh phone profile.");
            NewText(Marker,ident+disk+"\n");
            NewText(FirstRun,manifest.digest+"\n"+Name+"\n");
        }
        Ordinary(Marker,-1);
        string previous=File.ReadAllText(Marker);
        Require(previous.StartsWith(ident,StringComparison.Ordinal),"This profile belongs to a different build. Choose another data folder.");
        disk=ParseChoice(previous.Substring(ident.Length).Trim(),new int[]{6,8,10,12,16,24,32});
        Require(Free(folder)>=Reserve(folder),"Leave "+Reserve(folder)+" GiB free on the phone data drive before starting.");
        EnsurePrivate(Profile);
        Require(!Directory.EnumerateFileSystemEntries(Profile,"*.lock").Any(n=>!Same(Path.GetFileName(n),"multiinstance.lock")),
                "This phone is still open or shutting down. Close it and retry.");
        string index="avd.ini.encoding=UTF-8\npath="+Profile+"\ntarget=android-37.2\n";
        SaveOwned(DeviceIni,index);SaveOwned(ConfigIni,StartConfig());SaveOwned(PortFile,port.ToString());
    }
    private string First(string text){return text.Split('\n')[0].Trim();}
    private bool Probe(bool ready) {
        if(!File.Exists(Marker)||!Existing||!File.Exists(PortFile))return false;
        Ordinary(Marker,-1);
        if(!File.ReadAllText(Marker).StartsWith(manifest.build+"\n"+manifest.digest+"\n"+Name+"\n",StringComparison.Ordinal))return false;
        if(A("get-state",9000)!="device")return false;
        if(First(A("emu avd name",12000))!=Name||!Same(First(A("emu avd path",12000)),Profile))return false;
        if(!ready)return true;
        string props=A("shell \"getprop ro.kernel.qemu;getprop ro.product.cpu.abi;getprop ro.build.fingerprint;getprop ro.boot.vbmeta.digest;getprop sys.boot_completed;getprop ro.boot.veritymode;getenforce;getprop ro.crypto.state;getprop ro.crypto.type\"",30000);
        return props=="1\nx86_64\n"+manifest.fingerprint+"\n"+manifest.digest+"\n1\nenforcing\nEnforcing\nencrypted\nfile";
    }
    private void Ready(){
        Require(Probe(true),"Could not confirm the phone, system integrity, storage encryption and SELinux. No settings were changed.");
    }
    private static bool GameFiles(string name,string[] parts,string result) {
        Require(Regex.IsMatch(name,@"\A(?:[a-zA-Z0-9_]+[.])+[a-zA-Z0-9_]+\z"),"Invalid game ID.");
        var paths=result.Split(new[]{'\n'},StringSplitOptions.RemoveEmptyEntries);
        string module="Nu_"+name.Replace('.','_');
        string dir="package:/product/app/"+module+"/";
        if(paths.Length>0&&paths.All(p=>p.StartsWith("package:/data/app/",StringComparison.Ordinal)
                &&p.EndsWith(".apk",StringComparison.Ordinal)&&!p.Contains("/../"))) {
            // The user can install newer versions. Their split inventory belongs
            // to Android. Do not describe those updates as factory-verified.
            return false;
        }
        var expected=new HashSet<string>(StringComparer.Ordinal);
        expected.Add(dir+module+".apk");
        for(int i=0;i<parts.Length;i++){
            Require(parts[i]=="config.harures"+(i+1)+".apk","Unexpected game resource identity.");
            expected.Add(dir+parts[i]);
        }
        Require(expected.Count==paths.Length&&expected.SetEquals(paths),"Game resources missing  ·  "+name);
        return true;
    }
    private void VerifyApps() {
        var want=new HashSet<string>(manifest.apps,StringComparer.Ordinal);
        string paths=A("shell pm list packages -s --user 0",80000);
        foreach (var name in paths.Split('\n')){
            if(name.StartsWith("package:",StringComparison.Ordinal))want.Remove(name.Substring(8).Trim());
        }
        Require(want.Count==0,"Preinstalled apps missing  ·  "+String.Join(", ",want.Take(4)));
        int found=0,updates=0;
        foreach(var group in manifest.splits){
            Require(manifest.apps.Contains(group.Key)&&Regex.IsMatch(group.Key,@"\Aart\.haru\.nu\.[a-z0-9_]+\z"),"Unknown game.");
            string result=A("shell pm path --user 0 "+group.Key,40000);
            if(GameFiles(group.Key,group.Value,result))found+=group.Value.Length;
            else updates++;
        }
        string note=manifest.apps.Length+" apps registered   ·   "+found+" game resources";
        if(updates>0)note+="   ·   "+updates+" updated games managed by Android";
        Tell(note,93);
    }
    private void FirstSetup(){
        if(File.Exists(Setup))return;
        BrowserDefaults();
        Ready();
        string query="shell cmd package resolve-activity --brief --user 0 -a android.intent.action.MAIN -c android.intent.category.HOME";
        if(!A(query).EndsWith(manifest.home,StringComparison.Ordinal)){
            Ready();
            Require(A("shell cmd package set-home-activity --user 0 art.nu.home/.Home",60000).Contains("Success"),"Select nu_ Home when Android asks.");
        }
        Ready();
        Require(A(query).EndsWith(manifest.home,StringComparison.Ordinal),"Select nu_ Home in Android’s default apps.");
        A("shell input keyevent KEYCODE_HOME",45000);
        AwaitHome();
        NewText(Setup,manifest.build+"\n");
        Tell("First startup complete   ·   nu_ Home selected",98);
    }
    private void StartPhone(){
        CheckFiles(false);
        Host();ChoosePort(true);
        if(!Vacant(port)){
            Require(Probe(false),"This port is busy. No other devices were changed.");
            Ready();VerifyApps();FirstSetup();Tell("Your phone is already running.",100);return;
        }
        string accel=Run(Emulator,"-accel-check",45000);
        Require(Regex.IsMatch(accel,@"(?m)^\s*0\s*$") || accel.IndexOf("is installed and usable",StringComparison.OrdinalIgnoreCase)>=0,
            "The emulator needs hardware acceleration. See the Windows guide for the hypervisor check.");
        ChooseImages();NewOrExisting();RequireFactoryImages();Save();
        Require(Run(Emulator,"-list-avds",45000).Split('\n').Contains(Name),"Android Emulator could not read this virtual phone’s configuration.");
        Require(Vacant(port),"Another emulator is using the selected port. Retry after it stops.");
        string args="-avd "+Name+" -port "+port+" -no-snapshot -feature -QuickbootFileBacked -feature -Vulkan -feature Nfc -no-metrics -no-passive-gps -camera-back none -camera-front none -gpu "+graphics+" -memory "+memory+" -cores 4 -accel on -no-snapshot-save -no-snapshot-load";
        if(hidden)args+=" -no-window";
        if(silent||hidden)args+=" -no-audio";
        if(record>0)args+=" -record-session "+Name+"-"+Utc()+".webm,0,"+record;
        var pi=Command(Emulator,args,false);
        var watch=Stopwatch.StartNew();
        using(var emulator=Process.Start(pi)){
            Tell("Starting the virtual phone   ·   "+Name+"   ·   "+port,16);
            bool booted=false;
            long last=-30;
            while(watch.Elapsed.TotalMinutes<75){
                if(emulator.HasExited && emulator.ExitCode!=0)
                    throw new InvalidOperationException("Android Emulator exited with code "+emulator.ExitCode+". Check free memory and the graphics setting.");
                bool match=Probe(false);
                if(match && A("shell getprop sys.boot_completed",15000)=="1"){booted=true;break;}
                long s=(long)watch.Elapsed.TotalSeconds;
                if(s-last>=15){
                    Tell((match?"Android is starting":"Waiting for the emulator")+"   ·   "+(s/60)+"m "+(s%60)+"s",match?69:35);
                    last=s;
                }
                Thread.Sleep(2600);
            }
            Require(booted,"Startup took too long. Your data is preserved. Use Status to check the phone.");
            Ready();VerifyApps();
            FirstSetup();
            Tell("Phone ready   ·   "+(int)watch.Elapsed.TotalSeconds+" seconds",100);
        }
    }
    private void StopOrStatus(bool stop){
        Host();ChoosePort(false);
        Require(!Vacant(port)&&Probe(false),"This virtual phone is not running.");
        if(!stop){Ready();VerifyApps();Tell("Phone ready   ·   Android 17",100);return;}
        Require(Probe(false),"The phone connection changed. No stop command sent.");
        string reply=A("emu kill",20000);
        Require(reply.Contains("OK")||Vacant(port),"Close the virtual phone’s window to stop it.");
        for(int i=0;i<120&&!Vacant(port);i++)Thread.Sleep(1000);
        Require(Vacant(port),"The emulator is still closing. Allow it to finish.");
        Tell("Phone switched off. Saved data kept.",100);
    }
    public void Execute(string mode) {
        Configure();
        try {
            if(mode=="check"||mode=="quick"){CheckFiles(mode=="check");return;}
            using(var owner=new FileStream(Path.Combine(folder,Name+".inuse"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)){
                if(mode=="start")StartPhone();
                else if(mode=="cache")CachePhone();
                else if(mode=="core")StageCore();
                else if(mode=="apps")PrepareRuntime();
                else if(mode=="status"||mode=="stop")StopOrStatus(mode=="stop");
                else throw new ArgumentException("Use --start, --apps, --core, --cache, --check, --quick, --status or --stop.");
            }
        } catch(Exception ex){Tell("Review   ·   "+ex.Message,-1);throw;}
    }
 }
 internal static class Entry {
    [STAThread] public static int Main(string[] args) {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        bool cli=args.Any(arg=>new[]{"--start","--stop","--status","--apps","--core","--cache","--check","--quick"}.Contains(arg));
        try{
            var phone=new Phone();
            string mode="gui";
            for(int i=0;i<args.Length;i++){
                string v=args[i];
                switch(v){
                    case "--start":case "--stop":case "--status":case "--check":case "--quick":case "--apps":case "--core":case "--cache":
                        if(mode!="gui")throw new ArgumentException("Select only one action.");
                        mode=v.Substring(2);break;
                    case "--data":phone.folder=args[++i];break;
                    case "--sdk":phone.sdk=args[++i];break;
                    case "--disk":phone.disk=Phone.ParseChoice(args[++i],new int[]{6,8,10,12,16,24,32});break;
                    case "--memory":phone.memory=Phone.ParseChoice(args[++i],new int[]{4096,5120,6144});break;
                    case "--slot":phone.serialSlot=Phone.ParseChoice(args[++i],new int[]{0,1,2});break;
                    case "--record":phone.record=Phone.ParseChoice(args[++i],new int[]{120,180,240,300,480,600,900,1200,1800});break;
                    case "--software":phone.graphics="swangle";break;
                    case "--hardware":phone.graphics="host";break;
                    case "--headless":phone.hidden=true;break;
                    case "--quiet":phone.silent=true;break;
                    default:throw new ArgumentException("Unknown launcher option.");
                }
            }
            if(cli){phone.Execute(mode);return 0;}
            phone.saveChoice=true;
            Application.Run(new PanelWindow(phone));
            return 0;
        }catch(Exception e){
            if(!cli)MessageBox.Show(e.Message,"nu_ OS",MessageBoxButtons.OK,MessageBoxIcon.Warning);
            return 1;
        }
    }
 }
}
