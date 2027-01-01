// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import java.io.*;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

public final class ReleaseCheck {
    int passed=0,negative=0,count=0;
    void ok(boolean b,String why){if(!b)throw new AssertionError(why);passed++;}
    interface Test {void run()throws Exception;}
    void stops(Test t,String name)throws Exception{
        try{t.run();throw new AssertionError("Should stop "+name);}catch(IOException expected){negative++;}
    }
    static String read(Path p)throws IOException{return new String(Files.readAllBytes(p),StandardCharsets.UTF_8);}
    void test(Path d,Path tmp,Path root)throws Exception{
        String m=read(d.resolve("base.txt"));
        String auth=read(d.resolve("base.log")).replace("\r","");
        Catalog.signature(0,auth);passed++;
        stops(()->Catalog.signature(1,auth),"failed signature");
        stops(()->Catalog.signature(0,auth.replace("VALIDSIG","REMOVED")),"no signer");
        stops(()->Catalog.signature(0,auth.replace(Catalog.FINGERPRINT,"X")),"wrong key");
        stops(()->Catalog.signature(0,auth+auth),"duplicate signatures");
        stops(()->Catalog.signature(0,auth+"\n[GNUPG:] EXPSIG item"),"expired signer");
        stops(()->Catalog.signature(0,auth.replace(" 8 01 "," 2 01 ")),"obsolete digest");
        long now=Catalog.EARLIEST;
        stops(()->Catalog.release(m,"aarch64",now+4*Catalog.DAY,now,true),"stale archive");
        stops(()->Catalog.release(m,"aarch64",now-600001,now,true),"future archive");
        stops(()->Catalog.release(m,"aarch64",now,now+1,true),"older release");
        stops(()->Catalog.release(m.replace("Suite: stable","Suite: testing"),"x86_64",now,now,true),"wrong suite");
        stops(()->Catalog.release(m+"\nSuite: stable\n","aarch64",now,now,true),"duplicate field");
        stops(()->Catalog.release(m,"i686",now,now,true),"wrong ABI");
        for(String bad:new String[]{"1.6.1","1.05.2","1.5.0-0","1.5.5pre","1.5.5-2/","1.5.6~","1.5.0001","2:1.5.5-1","1.5.65555555"}){
            stops(()->Catalog.rank(bad),bad);
        }
        ok(Catalog.rank("1.5.10")>Catalog.rank("1.5.9-10"),"numeric patches");
        ok(Catalog.rank("1.5.5-2")>Catalog.rank("1.5.5-1"),"numeric revisions");
        Catalog.signature(0,read(d.resolve("now.log")));
        Catalog.Release online=Catalog.release(read(d.resolve("now.txt")),"aarch64",System.currentTimeMillis(),now,false);
        Catalog.Entry net=Catalog.packages(d.getParent().resolve("Packages").toFile(),online,"aarch64");
        net.allowed(Catalog.BASE,Catalog.BASE_SHA[0]);
        System.out.println("PASS  Second signed release  "+net.version);
        for(String arch:Catalog.ARCH){
            Catalog.Release release=Catalog.release(m,arch,now,now,true);
            ok(release.time==now,"time");
            Path a=d.resolve(arch);File index=a.resolve("Packages").toFile();
            Catalog.Entry pkg=Catalog.packages(index,release,arch);
            pkg.allowed(Catalog.BASE,Catalog.BASE_SHA[Catalog.abi(arch)]);
            stops(()->pkg.allowed("1.5.6",pkg.sha),"lower version");
            stops(()->pkg.allowed(pkg.version,"other"),"changed release");
            stops(()->Catalog.packages(index,new Catalog.Release(now,"unknown",release.size),arch),"changed index");
            File deb=new File(read(a.resolve("deb.txt")));
            File xz=tmp.resolve(arch+".xz").toFile();
            stops(()->LibraryPack.payload(index,pkg,xz),"incorrect archive digest");
            LibraryPack.payload(deb,pkg,xz);
            ok(Catalog.sha(xz).equals(read(a.resolve("data.sha256"))),"xz member");
            File libs=tmp.resolve(arch).toFile();ok(libs.mkdir(),"output");
            Path f=a.resolve("data.tar");
            SortedMap<String,String> actual;
            try(InputStream in=Files.newInputStream(f)){actual=LibraryPack.unpack(in,arch,libs,false);}
            ok(actual.size()==3,"all libraries");
            for(String name:Catalog.LIBS){
                String abi=arch.equals("aarch64")?"arm64-v8a":"x86_64";
                ok(actual.get(name).equals(Catalog.sha(root.resolve(abi+"/"+name).toFile())),"source hash");
            }
            try(InputStream in=Files.newInputStream(f)){ok(LibraryPack.unpack(in,arch,libs,true).equals(actual),"verify on restart");}
            try(InputStream in=Files.newInputStream(f)){stops(()->LibraryPack.unpack(in,arch,libs,false),"no overwrite");}
            try(InputStream in=Files.newInputStream(f)){stops(()->LibraryPack.unpack(in,arch.equals("aarch64")?"x86_64":"aarch64",libs,true),"ELF ABI");}
            File stray=new File(libs,"unexpected.so");
            ok(stray.createNewFile(),"new file");
            try(InputStream in=Files.newInputStream(f)){stops(()->LibraryPack.unpack(in,arch,libs,true),"additional library");}
            stops(()->LibraryPack.unpack(new ByteArrayInputStream(new byte[50]),arch,libs,true),"truncated tar");
            stops(()->LibraryPack.unpack(new ByteArrayInputStream(new byte[1024]),arch,libs,true),"empty tar");
            System.out.println("PASS  "+arch+" package "+pkg.version+"  "+actual.size()+" native engine libraries identical to offline build");
        }
        System.out.println("PASS  "+passed+" acceptance checks, "+negative+" rejection checks");
    }
    public static void main(String[] args)throws Exception{new ReleaseCheck().test(Paths.get(args[0]),Paths.get(args[1]),Paths.get(args[2]));}
}
