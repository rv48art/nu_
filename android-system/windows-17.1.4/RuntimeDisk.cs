// SPDX-License-Identifier: GPL-3.0-or-later
// Strict read-only cache of local APK code, engine pages and Android runtime.
// The raw original remains the backing file. No guest writes are permitted.
// https://www.qemu.org/docs/master/interop/qcow2.html
using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
namespace NuPhone {
 public sealed class PagePlan {
    public string image {get;set;}
    public string layout {get;set;}
    public string payload {get;set;}
    public string archive {get;set;}
    public long bytes {get;set;}
    public int unique {get;set;}
    public int local {get;set;}
 }
 internal sealed partial class Phone {
    private const int Page = 4096;
    private const int PayloadUnit=2097152;
    private string RuntimeArchive {get{return LocalPath(Path.Combine(basePath,"Cache","Phone.data"));}}
    private string RuntimeFolder {get{return LocalPath(Path.Combine(folder,"apps-"+manifest.build));}}
    private string RuntimeImage {get{return LocalPath(Path.Combine(RuntimeFolder,"x86_64","system.img"));}}
    public bool CanPrepare {get{try{return !Cached && manifest.plan!=null && File.Exists(RuntimeArchive);}catch{return false;}}}
    public bool HasRuntime {get{try{return !Cached && manifest.plan!=null && File.Exists(RuntimeImage);}catch{return false;}}}
    public int RuntimeGiB {get{return manifest.plan==null?0:(int)Units((long)manifest.plan.unique*Page+67108864L+manifest.files.Sum(file=>file.size),GiB);}}
    internal string Preferred(bool full,bool apps,bool system){
        int i=(full?4:0)|(apps?2:0)|(system?1:0);
        Require(manifest.storagePolicy!=null && manifest.storagePolicy.Length==8,"Review this phone's storage policy.");
        string selected=manifest.storagePolicy[i];
        Require(selected=="full"||selected=="apps"||selected=="startup"||selected=="original","Check the storage plan.");
        return selected;
    }
    private static void ReadAll(Stream input,byte[] buffer,int length){
        Require(length>=0&&length<=buffer.Length,"Invalid cache block.");
        int n=0;
        while(n<length) {
            int k=input.Read(buffer,n,length-n);
            Require(k>0,"A cache file is incomplete.");
            n+=k;
        }
    }
    private static string Sum(Stream input){
        using(var sha=SHA256.Create())return Hex(sha.ComputeHash(input));
    }
    private PagePlan Plan(){
        Product();
        var p=manifest.plan;
        Require(p!=null && p.image=="64cc9c04f117ad0843356332036182db80d7dd01a3cf3ede9336c58a1eed9f81" &&
            p.unique>160000 && p.unique<1350000 && p.local>p.unique && p.local<manifest.imageSize/Page &&
            p.bytes>0&&p.bytes<5500000000L,"Missing or unsupported edition.");
        return p;
    }
    private int[] RuntimeMap(){
        PagePlan p=Plan();
        int n=(int)(manifest.imageSize/Page);
        byte[] raw=new byte[checked(n*4)];
        using(var resource=Assembly.GetExecutingAssembly().GetManifestResourceStream("Performance")){
            Require(resource!=null,"Missing cache index.");
            using(var zip=new GZipStream(resource,CompressionMode.Decompress)){
                ReadAll(zip,raw,raw.Length);
                Require(zip.ReadByte()==-1,"Unexpected mapping length.");
            }
        }
        using(var src=new MemoryStream(raw,false))Require(Sum(src)==p.layout,"Cache index failed verification.");
        int[] table=new int[n];
        Buffer.BlockCopy(raw,0,table,0,raw.Length);
        return table;
    }

    private byte[] RuntimeHeader(int[] table){
        var p=Plan();
        var region=Product();
        string origin=CoreSource;
        Ordinary(origin,manifest.imageSize);
        var drive=new DriveInfo(Path.GetPathRoot(origin));
        Require(drive.IsReady&&(drive.DriveType==DriveType.Fixed||drive.DriveType==DriveType.Removable),"Keep the original drive connected.");
        byte[] backing=utf8.GetBytes(origin);
        Require(backing.Length>4 && backing.Length<1024,"Please shorten the original folder name.");
        int count=(int)(manifest.imageSize/Page);
        int start=(int)(region.offset/Page),end=(int)((region.offset+region.length)/Page);
        Require(table.Length==count&&BitConverter.IsLittleEndian&&manifest.imageSize%Page==0,"Invalid page count.");
        ushort[] refs=new ushort[p.unique];
        int used=0,distinct=0;
        for(int i=0;i<count;i++){
            int t=table[i];
            if(t==0){
                if(i<start||i>=end)throw new IOException("Missing Android system page.");
                continue;
            }
            if(t<1||t>refs.Length||refs[t-1]==65535)throw new IOException("Invalid cache page reference.");
            if(refs[t-1]++==0)distinct++;
            used++;
        }
        Require(distinct==p.unique && used==p.local,"Incomplete application cache.");
        int l2=(int)Units(count,Page/8),l1=(int)Units(l2,Page/8),blocks=1,dirs=1,first=0;
        for(;;){
            first=checked(1+dirs+l1+blocks+l2);
            int next=(int)Units(first+p.unique,Page/2);
            if(next==blocks)break;
            blocks=next;
            dirs=(int)Units(blocks,Page/8);
        }
        int l1start=1+dirs,blockStart=l1start+l1,l2start=blockStart+blocks;
        Require(first==l2start+l2 && dirs<=2 && l1<=64 && first<17000,"Storage table limits.");
        var h=new byte[checked(first*Page)];
        Put(h,0,0x514649fb,4);Put(h,4,2,4);
        Put(h,8,96,8);Put(h,16,(ulong)backing.Length,4);
        Put(h,20,12,4);Put(h,24,(ulong)manifest.imageSize,8);
        Put(h,36,(ulong)l2,4);Put(h,40,(ulong)l1start*Page,8);
        Put(h,48,Page,8);Put(h,56,(ulong)dirs,4);
        Put(h,72,0xe2792aca,4);Put(h,76,3,4);
        h[80]=(byte)'r';h[81]=(byte)'a';h[82]=(byte)'w';
        Buffer.BlockCopy(backing,0,h,96,backing.Length);
        for(int i=0;i<blocks;i++)Put(h,Page+8*i,(ulong)(blockStart+i)*Page,8);
        for(int i=0;i<first;i++)Put(h,blockStart*Page+2*i,1,2);
        for(int i=0;i<p.unique;i++)Put(h,blockStart*Page+2*(first+i),refs[i],2);
        for(int i=0;i<l2;i++)Put(h,l1start*Page+8*i,Copied|(ulong)(l2start+i)*Page,8);
        for(int i=0;i<count;i++){
            int t=table[i];
            if(t!=0){
                ulong pos=(ulong)(first+t-1)*Page;
                if(refs[t-1]==1)pos|=Copied;
                Put(h,l2start*Page+8*i,pos,8);
            }
        }
        return h;
    }
    private void CheckRuntime(string path,byte[] header) {
        PagePlan p=Plan();
        long length=header.Length+(long)p.unique*Page;
        Ordinary(path,length);
        using(var f=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read,1048576,FileOptions.SequentialScan)){
            var buf=new byte[PayloadUnit];
            for(int i=0;i<header.Length;){
                int n=Math.Min(buf.Length,header.Length-i);
                ReadAll(f,buf,n);
                for(int j=0;j<n;j++)
                    if(buf[j]!=header[i+j])throw new IOException("The local disk map changed. Choose a new phone data folder.");
                i+=n;
            }
            Require(Sum(f)==p.payload && f.Position==length,"The local Android or app files failed verification. Choose a new data folder.");
        }
    }
    private void CheckArchive(FileStream archive){
        var p=Plan();
        Require(archive.Length==p.bytes && archive.Position==0 && Sum(archive)==p.archive,"Check the Phone.data file from this release.");
        archive.Position=0;
    }
    private void Inflate(Stream archive,Stream output){
        PagePlan p=Plan();
        byte[] data=new byte[PayloadUnit];
        byte[] compressed=new byte[PayloadUnit+65536];
        var size=new byte[8];
        long left=(long)p.unique*Page;
        var timer=Stopwatch.StartNew();
        while(left>0){
            ReadAll(archive,size,8);
            int plain=BitConverter.ToInt32(size,0),length=BitConverter.ToInt32(size,4);
            Require(plain==Math.Min(left,PayloadUnit)&&length>0&&length<=compressed.Length,"Invalid application cache block.");
            ReadAll(archive,compressed,length);
            using(var input=new MemoryStream(compressed,0,length,false))
            using(var zip=new DeflateStream(input,CompressionMode.Decompress)){
                ReadAll(zip,data,plain);
                Require(zip.ReadByte()==-1,"Unexpected Android cache data.");
            }
            output.Write(data,0,plain);
            left-=plain;
            if(timer.ElapsedMilliseconds>1600){
                Require(Free(folder)>=Reserve(folder),"Keep more space available on the data drive.");
                Tell("Preparing Android and app files   ·   "+(archive.Position*100/p.bytes)+"%",34+(int)(archive.Position*53/p.bytes));timer.Restart();
            }
        }
        Require(archive.ReadByte()==-1,"Extra application cache data.");
    }
    private void PrepareRuntime() {
        Require(!Cached,"This phone already has the full local image.");
        CheckFilesAt(Original,false,false);
        var p=Plan();
        byte[] h=RuntimeHeader(RuntimeMap());
        if(!File.Exists(RuntimeImage)){
            Require(Fits(folder,RuntimeGiB+(Existing?0:disk)),"Allow "+RuntimeGiB+" GiB beyond phone storage.");
            string archive=RuntimeArchive;
            Ordinary(archive,p.bytes);
            EnsurePrivate(RuntimeFolder);
            BootFiles(RuntimeImage,true);
            string temp=Path.Combine(RuntimeFolder,"prepare-"+Guid.NewGuid().ToString("N")+".partial");
            using(var src=new FileStream(archive,FileMode.Open,FileAccess.Read,FileShare.Read,1048576,FileOptions.SequentialScan)){
                Tell("Verifying Android and app files…",14);
                CheckArchive(src);
                using(var output=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None,1048576)){
                    output.Write(h,0,h.Length);Inflate(src,output);output.Flush(true);
                }
            }
            Tell("Verifying local files…",90);
            CheckRuntime(temp,h);
            File.Move(temp,RuntimeImage);
        }
        BootFiles(RuntimeImage,false);
        CheckRuntime(RuntimeImage,h);
        Save();
        Tell("Phone cache verified. Keep the original drive connected.",100);
    }
 }
}
