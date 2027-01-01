// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Text;
using System.Linq;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Diagnostics;
using System.Globalization;
using System.Threading;
using System.Text.RegularExpressions;

namespace NuPhone {
 internal sealed partial class Phone {
    private string Original { get {return manifest.trial ? manifest.previewRoot : Path.Combine(basePath,"system","x86_64");} }
    private string Replica { get {return Path.Combine(folder,"os-"+manifest.build,"x86_64");} }
    private string CacheTag {get{return Path.Combine(folder,"os-"+manifest.build,"verified.txt");}}
    public bool Cached {
        get {try {return File.Exists(CacheTag)&&Directory.Exists(Replica)&&new FileInfo(CacheTag).Length<1000&&File.ReadAllText(CacheTag)==manifest.digest+"\n";}catch{return false;}}
    }
    private string Images {get{return Cached?Replica:Original;}}
    public int CacheGiB {get{return (int)((manifest.imageSize+manifest.files.Sum(f=>f.size)+GiB-1)/GiB);}}
    private static bool WindowsDrive(string file) {
        return Same(Path.GetPathRoot(file),Path.GetPathRoot(Environment.SystemDirectory));
    }
    private static bool Suitable(string file) {
        try {
            var d=new DriveInfo(Path.GetPathRoot(file));
            return d.IsReady&&d.DriveFormat=="NTFS"&&d.DriveType==DriveType.Fixed;
        }catch{return false;}
    }
    private static int Reserve(string f){return WindowsDrive(f)?15:2;}
    private static bool Fits(string f,int n){return Suitable(f)&&Free(f)>=n+Reserve(f);}
    private static string Deep(string path){
        Ordinary(path,-1);
        LocalPath(Path.GetDirectoryName(path));
        return path;
    }
    private void CheckSet(string dir){
        var items=new HashSet<string>(manifest.files.Select(q=>q.path.Replace('/','\\')),StringComparer.OrdinalIgnoreCase);
        items.Add("system.img");
        var dirs=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach(string name in items){
            string parent=Path.GetDirectoryName(name);
            while(!String.IsNullOrEmpty(parent)){dirs.Add(parent);parent=Path.GetDirectoryName(parent);}
        }
        var pending=new Stack<string>();
        pending.Push(dir);
        while(pending.Count>0){
            string current=pending.Pop();
            foreach(string path in Directory.EnumerateFileSystemEntries(current)){
                var attrs=File.GetAttributes(path);
                string rel=path.Substring(dir.Length+1);
                Require((attrs&FileAttributes.ReparsePoint)==0,"A system file is linked. Use the original build.");
                if((attrs&FileAttributes.Directory)!=0){
                    Require(dirs.Contains(rel),"Unexpected system folder  ·  "+rel);pending.Push(path);
                }else Require(items.Remove(rel),"Unexpected system file  ·  "+rel);
            }
        }
        Require(items.Count==0,"Incomplete operating system.");
    }
    private void CachePhone(){
        Require(Suitable(folder),"Select an internal NTFS data drive in Settings first.");
        if(Cached){CheckFiles(true);return;}
        string input=LocalPath(Original), copy=LocalPath(Replica);
        Require(!Same(input,copy)&&!copy.StartsWith(input+"\\",StringComparison.OrdinalIgnoreCase),"Keep phone data separate from the system.");
        Require(Directory.Exists(input),"Keep the system folder beside the launcher.");
        CheckSet(input);
        Require(!File.Exists(CacheTag),"Existing local copy needs review. Choose another data folder.");
        string staging=Path.GetDirectoryName(copy);
        var parts=new List<Asset>(manifest.files);
        parts.Add(new Asset {path="system.img",size=manifest.imageSize});
        long total=parts.Sum(f=>f.size),written=0;
        string marker=Path.Combine(staging,"build.txt");
        if(!Directory.Exists(staging)){
            Require(Fits(folder,CacheGiB+(Existing?0:disk)),"Allow space for the system and virtual phone data on an internal NTFS drive.");
            EnsurePrivate(staging);
            NewText(marker,manifest.build+"\n"+manifest.digest+"\n");
        }
        Ordinary(marker,-1);
        Require(File.ReadAllText(marker)==manifest.build+"\n"+manifest.digest+"\n","A different build already uses this folder.");
        EnsurePrivate(copy);
        var tick=Stopwatch.StartNew();
        byte[] chunk=new byte[4*1024*1024];
        foreach(var a in parts){
            string from=Deep(Path.Combine(input,a.path));
            string dest=Path.GetFullPath(Path.Combine(copy,a.path));
            Require(dest.StartsWith(copy+"\\",StringComparison.OrdinalIgnoreCase),"Unexpected system path.");
            EnsurePrivate(Path.GetDirectoryName(dest));
            string temp=dest+".transfer";
            Ordinary(from,a.size);
            if(File.Exists(dest)){
                Ordinary(dest,a.size);
                written+=a.size;continue;
            }
            if(File.Exists(temp))Ordinary(temp,-1);
            using(var src=new FileStream(from,FileMode.Open,FileAccess.Read,FileShare.Read,1024*1024,FileOptions.SequentialScan))
            using(var output=new FileStream(temp,FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None,1024*1024)){
                long has=output.Length;
                Require(has<=a.size,"Incomplete transfer has an unexpected size.");
                if(has>0){
                    byte[] prior=new byte[chunk.Length];
                    long left=has;
                    while(left>0){
                        int n=(int)Math.Min(left,prior.Length);
                        Require(output.Read(prior,0,n)==n&&src.Read(chunk,0,n)==n,"Interrupted transfer. Check the original files.");
                        for(int i=0;i<n;i++)if(prior[i]!=chunk[i])throw new IOException("Local transfer differs from the original. Choose a new data folder.");
                        left-=n;
                    }
                    written+=has;
                }
                Require(Fits(folder,(int)((total-written+GiB-1)/GiB)+(Existing?0:disk)),"More space is needed. Use Settings to select another drive.");
                int read;
                while((read=src.Read(chunk,0,chunk.Length))>0){
                    output.Write(chunk,0,read);written+=read;
                    if(tick.ElapsedMilliseconds>=1800){
                        Require(Free(folder)>=Reserve(folder),"Data drive is getting full. Transfer paused.");
                        Tell("Copying to local storage   ·   "+(written*100/total)+"%",(int)(written*48/total));tick.Restart();
                    }
                }
                output.Flush(true);
                Require(output.Length==a.size,"Copy incomplete.");
            }
            File.Move(temp,dest);
        }
        CheckFilesAt(copy,true,true);
        NewText(CacheTag,manifest.digest+"\n");
        Save();
        Tell("Local copy verified. Start phone to use it.",100);
    }
    private void AwaitHome(){
        var sw=Stopwatch.StartNew();
        long last=-30;
        bool requested=false;
        while(sw.Elapsed.TotalSeconds<150){
            string f=A("shell \"dumpsys window | grep mCurrentFocus | head -1\"",20000);
            if(f.Contains("Application Not Responding:"))
                throw new InvalidOperationException("Android is waiting for input. Check the phone window and try again. A local copy can improve boot time.");
            if(f.Contains("art.nu.home/")&&f.Contains("Home"))return;
            if(!requested && sw.Elapsed.TotalSeconds>3 && (f.Contains("ResolverActivity")||f.Contains("com.android.launcher3/")||f=="mCurrentFocus=null")){
                Ready();
                A("shell am start -W --user 0 -a android.intent.action.MAIN -c android.intent.category.HOME -n art.nu.home/.Home",60000);
                requested=true;
            }
            if((long)sw.Elapsed.TotalSeconds-last>15){
                Tell("Waiting for nu_ Home to appear…",96);last=(long)sw.Elapsed.TotalSeconds;
            }
            Thread.Sleep(1800);
        }
        throw new InvalidOperationException("Home has not appeared yet. Check the phone window and select nu_ Home if asked.");
    }
 }
}
