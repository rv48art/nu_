// SPDX-License-Identifier: GPL-3.0-or-later
// Read-only startup cache for the emulator. No system data is modified.
// Reference https://www.qemu.org/docs/master/interop/qcow2.html
using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Diagnostics;
using System.Security.Cryptography;

namespace NuPhone {
 internal sealed partial class Phone {
    // All cached runs and the product boundary use units of 4 KiB.
    private const int Cluster=4096;
    private const ulong Copied=1UL<<63;
    private string CoreSource {get{return LocalPath(Path.Combine(Original,"system.img"));}}
    private string CoreFolder {get{return LocalPath(Path.Combine(folder,"startup-"+manifest.build));}}
    private string CoreImage {get{return LocalPath(Path.Combine(CoreFolder,"x86_64","system.img"));}}
    public bool HasCore {get{try{return !Cached && File.Exists(CoreImage);}catch{return false;}}}
    private static long Units(long n,long size){return checked((n+size-1)/size);}
    private static void Put(byte[] data,int pos,ulong value,int bytes) {
        for(int i=bytes-1;i>=0;i--){data[pos+i]=(byte)value;value>>=8;}
        Require(value==0,"Storage index overflow.");
    }
    private Region Product() {
        Require(!manifest.trial && manifest.build=="NU17RC05" && manifest.imageSize==21244149760L,
                "This image requires its own startup cache.");
        long at=0;
        var list=manifest.regions;
        Require(list!=null&&list.Length==11,"Unexpected system partition map.");
        foreach(Region r in list){
            Require(r.offset==at&&r.length>0&&r.length<=manifest.imageSize-at,"System regions are incomplete.");
            at+=r.length;
        }
        var app=list.Single(r=>r.name=="product");
        Require(at==manifest.imageSize && app.offset==1617952768L && app.offset+app.length==21131325440L &&
                app.offset%Cluster==0&&app.length%Cluster==0&&at%Cluster==0,"Unexpected application region.");
        return app;
    }

    // Only the verified original, on a physical local drive, may supply the
    // missing region. Derive and check every mapping byte on every startup.
    private byte[] CoreHeader() {
        var app=Product();
        string origin=CoreSource;
        Ordinary(origin,manifest.imageSize);
        var diskDrive=new DriveInfo(Path.GetPathRoot(origin));
        Require(diskDrive.IsReady&&(diskDrive.DriveType==DriveType.Fixed||diskDrive.DriveType==DriveType.Removable),
                "Keep the original image on a local disk.");
        byte[] backing=utf8.GetBytes(origin);
        Require(backing.Length>4 && backing.Length<1024,"Please shorten the original folder name.");
        int blocks=checked((int)(manifest.imageSize/Cluster)),p=(int)(app.offset/Cluster),q=(int)((app.offset+app.length)/Cluster);
        int level1=(int)Units(blocks,Cluster/8);
        int tables=checked((int)Units((long)level1*8,Cluster));
        Require(tables==20 && level1==10130,"Image index size changed.");
        int refs=1,used=blocks-(q-p),fixedCount=2+tables+level1;
        while(Units(fixedCount+refs+used,Cluster/2)>refs)refs++;
        Require(refs<=Cluster/8,"Reference table too large.");
        int dataStart=fixedCount+refs;
        var b=new byte[checked(dataStart*Cluster)];
        // Version 2 header. Raw backing format is explicit. No encryption,
        // compression, external data, snapshots, bitmaps or writable drives.
        Put(b,0,0x514649fb,4);Put(b,4,2,4);
        Put(b,8,96,8);Put(b,16,(ulong)backing.Length,4);
        Put(b,20,12,4);Put(b,24,(ulong)manifest.imageSize,8);
        Put(b,36,(ulong)level1,4);Put(b,40,2UL*Cluster,8);
        Put(b,48,Cluster,8);Put(b,56,1,4);
        Put(b,72,0xe2792aca,4);Put(b,76,3,4);
        b[80]=(byte)'r';b[81]=(byte)'a';b[82]=(byte)'w';
        Buffer.BlockCopy(backing,0,b,96,backing.Length);
        for(int i=0;i<refs;i++)Put(b,Cluster+8*i,(ulong)(2+tables+i)*Cluster,8);
        for(int i=0;i<dataStart+used;i++)Put(b,(2+tables)*Cluster+2*i,1,2);
        int l2=2+tables+refs;
        for(int i=0;i<level1;i++)Put(b,2*Cluster+8*i,Copied|(ulong)(l2+i)*Cluster,8);
        int next=dataStart;
        for(int i=0;i<blocks;i++)if(i<p||i>=q){
            Put(b,l2*Cluster+8*i,Copied|(ulong)(next++)*Cluster,8);
        }
        Require(next==dataStart+used,"Startup layout error.");
        return b;
    }
    private void CheckCore(string f,byte[] meta) {
        long size=checked(manifest.imageSize-Product().length+meta.Length);
        Ordinary(f,size);
        string fail="Startup cache changed. Use the original build and a new data folder.";
        using(var input=new FileStream(f,FileMode.Open,FileAccess.Read,FileShare.Read,1024*1024,FileOptions.SequentialScan)){
            var buf=new byte[2*1024*1024];
            for(int i=0;i<meta.Length;){
                int n=input.Read(buf,0,Math.Min(buf.Length,meta.Length-i));
                Require(n>0,fail);
                for(int j=0;j<n;j++)if(buf[j]!=meta[i+j])throw new IOException(fail);
                i+=n;
            }
            foreach(var region in manifest.regions){
                if(region.name=="product")continue;
                using(var hash=SHA256.Create()){
                    long left=region.length;
                    while(left>0){
                        int n=input.Read(buf,0,(int)Math.Min(buf.Length,left));
                        Require(n>0,fail);
                        hash.TransformBlock(buf,0,n,buf,0);
                        left-=n;
                    }
                    hash.TransformFinalBlock(buf,0,0);
                    Require(Hex(hash.Hash)==region.digest,"Startup cache integrity check failed for "+region.name+".");
                }
            }
            Require(input.Position==size && input.ReadByte()==-1,fail);
        }
    }

    private void StageCore() {
        Require(!Cached,"This phone already has the full local image.");
        CheckFilesAt(Original,false,false);
        byte[] meta=CoreHeader();
        long bytes=meta.Length+manifest.imageSize-Product().length;
        if(!File.Exists(CoreImage)){
            Require(Fits(folder,(int)Units(bytes,GiB)+(Existing?0:disk)),"Allow 2 GiB for startup files in addition to the phone storage.");
            EnsurePrivate(CoreFolder);
            BootFiles(CoreImage,true);
            string temp=Path.Combine(CoreFolder,"write-"+Guid.NewGuid().ToString("N")+".partial");
            using(var src=new FileStream(CoreSource,FileMode.Open,FileAccess.Read,FileShare.Read,1024*1024,FileOptions.SequentialScan))
            using(var dest=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None,1024*1024)){
                dest.Write(meta,0,meta.Length);
                var buf=new byte[4*1024*1024];
                var timer=Stopwatch.StartNew();
                foreach(var region in manifest.regions){
                    if(region.name=="product")continue;
                    src.Position=region.offset;
                    long left=region.length;
                    while(left>0){
                        int n=src.Read(buf,0,(int)Math.Min(left,buf.Length));
                        Require(n>0,"Original disk read interrupted.");
                        dest.Write(buf,0,n);left-=n;
                        if(timer.ElapsedMilliseconds>1700){
                            Require(Free(folder)>=Reserve(folder),"Data drive is getting full. Keep additional space available.");
                            Tell("Preparing startup files   ·   "+(dest.Position*100/bytes)+"%",(int)(dest.Position*86/bytes));timer.Restart();
                        }
                    }
                }
                dest.Flush(true);
                Require(dest.Length==bytes,"Incomplete cache.");
            }
            Tell("Verifying startup files…",90);
            CheckCore(temp,meta);
            File.Move(temp,CoreImage);
        }
        BootFiles(CoreImage,false);
        CheckCore(CoreImage,meta);
        Save();
        Tell("Startup files verified. Keep the original drive connected.",100);
    }
 }
}
