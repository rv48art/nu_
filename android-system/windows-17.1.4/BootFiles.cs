// SPDX-License-Identifier: GPL-3.0-or-later
// Android Emulator can resolve system.img by its AVD search path, independent
// of the -system option. Use a complete verified image directory as the first
// and only image.sysdir entry. No runtime files are added to the SDK.
using System;
using System.IO;
using System.Security.Cryptography;
using System.Linq;
namespace NuPhone {
 internal sealed partial class Phone {
    private string ActiveImages;
    private string ActivePath {get{return ActiveImages??Images;}}
    private void CheckCompanion(string f,Asset meta){
        Ordinary(f,meta.size);
        using(var reader=File.OpenRead(f))
        using(var alg=SHA256.Create()){
            Require(Hex(alg.ComputeHash(reader))==meta.digest,"Companion file changed   ·   "+meta.path);
        }
    }
    private void BootFiles(string image,bool create) {
        Require(!Cached&&Same(Path.GetFileName(image),"system.img"),"Check phone cache path.");
        string dir=LocalPath(Path.GetDirectoryName(image));
        string parent=LocalPath(Path.GetDirectoryName(dir));
        Require(Same(Path.GetFileName(dir),"x86_64")&&(Same(parent,CoreFolder)||Same(parent,RuntimeFolder)),"Cache path mismatch.");
        Require(manifest.files.Length==21,"Verify system companions.");
        if(create)EnsurePrivate(dir);
        else CheckSet(dir);
        foreach(var entry in manifest.files){
            var input=LocalPath(Path.Combine(Original,entry.path));
            var output=LocalPath(Path.Combine(dir,entry.path));
            Require(input.StartsWith(Original+"\\",StringComparison.OrdinalIgnoreCase) &&
                output.StartsWith(dir+"\\",StringComparison.OrdinalIgnoreCase),"Companion outside the cache.");
            if(create&&!File.Exists(output)){
                string tmp=Path.Combine(parent,"asset-"+Guid.NewGuid().ToString("N")+".partial");
                Ordinary(input,entry.size);
                EnsurePrivate(Path.GetDirectoryName(output));
                using(var src=File.OpenRead(input))
                using(var dest=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None)){
                    src.CopyTo(dest,1048576);dest.Flush(true);
                }
                CheckCompanion(tmp,entry);
                File.Move(tmp,output);
            }
            CheckCompanion(output,entry);
        }
    }
    private void RequireFactoryImages(){
        // Do not allow optional images in userdata to shadow the system,
        // boot policy, vendor disk, kernel or ramdisk chosen above.
        foreach(string name in new[]{"system.img","system-qemu.img","system.img.qcow2","vendor.img","vendor-qemu.img","vendor.img.qcow2",
                 "ramdisk.img","kernel-ranchu","kernel-qemu","VerifiedBootParams.textproto","advancedFeatures.ini"}){
            string overrideFile=Path.Combine(Profile,name);
            Require(!File.Exists(overrideFile)&&!Directory.Exists(overrideFile),"A local override was found. Use an unmodified phone data folder.");
        }
    }
    private void ChooseImages(){
        string mode=Preferred(Cached,HasRuntime,HasCore);
        ActiveImages=null;
        if(mode=="apps"){
            Tell("Checking the phone cache…",10);
            BootFiles(RuntimeImage,false);
            CheckRuntime(RuntimeImage,RuntimeHeader(RuntimeMap()));
            ActiveImages=LocalPath(Path.GetDirectoryName(RuntimeImage));
            Tell("Verified local Android and app files",13);
        }
        if(mode=="startup"){
            BootFiles(CoreImage,false);
            CheckCore(CoreImage,CoreHeader());
            ActiveImages=LocalPath(Path.GetDirectoryName(CoreImage));
            Tell("Verified startup files   ·   Original apps on disk",13);
        }
    }
 }
}
