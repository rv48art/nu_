// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import java.io.*;
import java.util.*;
import java.security.*;
import java.nio.file.*;

public final class Interop{
    public static void main(String[] args)throws Exception{
        Container codec=new Container(new FileInputStream(args[0]));
        Path root=Paths.get(args[1]);
        int count=0;
        for(File f:Objects.requireNonNull(root.toFile().listFiles())){
            if(!f.isFile()||!codec.encoded(Container.ext(f.getName())))continue;
            byte[] data=Files.readAllBytes(f.toPath());
            ByteArrayOutputStream restored=new ByteArrayOutputStream();
            Container.Info info=codec.decode(new ByteArrayInputStream(data),restored,Container.ext(f.getName()),8L<<20,null);
            byte[] raw=Files.readAllBytes(root.resolve(info.original()));
            if(!MessageDigest.isEqual(raw,restored.toByteArray()))throw new AssertionError(info.original());
            ByteArrayOutputStream encoded=new ByteArrayOutputStream();
            Container.Info check=codec.encode(new ByteArrayInputStream(raw),encoded,info.original(),raw.length,false,null);
            if(!check.hash.equals(info.hash))throw new AssertionError(info.hash);
            Files.write(root.resolve("java").resolve(info.encoded()),encoded.toByteArray());
            for(int i:new int[]{0,7,8,10,11,12,23,24,data.length/2,data.length-64,data.length-32,data.length-1}){
                byte[] damaged=data.clone();damaged[i]^=1;
                try{
                    codec.decode(new ByteArrayInputStream(damaged),null,info.type,8L<<20,null);
                    throw new AssertionError("Corruption accepted "+i);
                }catch(IOException expected){}
            }
            count++;
        }
        if(count<10)throw new AssertionError("Too few cases");
        System.out.println("PASS JVM · "+count+" formats and "+(count*12)+" altered files");
    }
}
