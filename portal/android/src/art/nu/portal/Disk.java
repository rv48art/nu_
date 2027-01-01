// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.portal;

import android.content.Context;
import android.content.res.AssetManager;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import java.io.*;
import java.nio.channels.FileLock;
import java.security.*;
import java.util.Locale;

final class Disk implements AutoCloseable {
    private final AssetManager assets;
    private final File dir;
    private RandomAccessFile handle;
    private FileLock lock;
    final File kernel, firmware, rom, home;
    private final File created;
    static final class Problem extends IOException {
        Problem(String message){super(message);}
    }

    Disk(Context app) throws IOException {
        assets=app.getAssets();
        dir=new File(app.getNoBackupFilesDir().getCanonicalFile(),"portal");
        if((!dir.isDirectory()&&!dir.mkdirs())||!dir.equals(dir.getCanonicalFile()))
            throw new Problem("Could not open private storage.");
        kernel=path("Image");rom=path("system.squashfs");firmware=path("fw_jump.bin");home=path("home.ext4");created=path("installed");
    }
    private File path(String name) throws IOException {
        File file=new File(dir,name);
        if(!file.getCanonicalFile().equals(file))throw new Problem("Check the private storage path.");
        return file;
    }
    private void directorySync() throws IOException {
        try {
            FileDescriptor fd=Os.open(dir.getAbsolutePath(),OsConstants.O_RDONLY|OsConstants.O_NOFOLLOW|OsConstants.O_CLOEXEC,0);
            try {if(!OsConstants.S_ISDIR(Os.fstat(fd).st_mode))throw new IOException("Storage directory changed");Os.fsync(fd);}finally{Os.close(fd);}
        }catch(ErrnoException e){throw new Problem("Private storage could not be synchronized.");}
    }
    private static String hash(InputStream in,OutputStream out,long size) throws IOException {
        MessageDigest sha;
        try {sha=MessageDigest.getInstance("SHA-256");}
        catch(NoSuchAlgorithmException e){throw new IOException(e);}
        byte[] chunk=new byte[128*1024];
        int n;
        while((n=in.read(chunk))!=-1){
            size-=n;
            if(size<0)throw new Problem("A system file is larger than expected.");
            sha.update(chunk,0,n);
            if(out!=null)out.write(chunk,0,n);
        }
        if(size!=0)throw new Problem("A system file is incomplete.");
        StringBuilder text=new StringBuilder(64);
        for(byte b:sha.digest())text.append(String.format(Locale.ROOT,"%02x",b&255));
        return text.toString();
    }
    static boolean matches(File file,String digest,long size) throws IOException {
        if(!file.isFile()||file.length()!=size)return false;
        try(InputStream in=new FileInputStream(file)){return digest.equals(hash(in,null,size));}
    }
    private void extract(File dest,String digest,long size,boolean data) throws IOException {
        if(!data&&matches(dest,digest,size))return;
        if(data&&dest.exists())throw new Problem("The private disk already exists.");
        if(dir.getUsableSpace()<size+(64L<<20))
            throw new Problem("Free at least 250 MB on this phone and try again. Your saved disk is unchanged.");
        File temp=path(dest.getName()+".preparing");
        if(temp.exists()&&!temp.delete())throw new Problem("Could not prepare private storage.");
        if(!temp.createNewFile())throw new Problem("Could not prepare the Linux files.");
        try{
            try(InputStream in=assets.open("guest/"+dest.getName(),AssetManager.ACCESS_STREAMING);
                FileOutputStream out=new FileOutputStream(temp)){
                if(!digest.equals(hash(in,out,size)))throw new Problem("System file verification failed.");
                out.getFD().sync();
            }
            if(!matches(temp,digest,size))throw new Problem("Stored system file verification failed.");
            try{
                // The app-private directory is locked. The seed move denies replacement.
                if(data)java.nio.file.Files.move(temp.toPath(),dest.toPath());
                else Os.rename(temp.getAbsolutePath(),dest.getAbsolutePath());
            }catch(ErrnoException e){throw new Problem("Could not stage a verified system file ("+e.errno+").");}
            catch(IOException e){throw new Problem("Could not create the private disk. Free some space and try again.");}
            directorySync();
        }finally{
            if(temp.exists())temp.delete();
        }
    }
    static boolean isHome(File file) throws IOException {
        if(!file.isFile()||file.length()!=Images.STORE_BYTES)return false;
        try(RandomAccessFile r=new RandomAccessFile(file,"r")){
            r.seek(1024+56);
            if(r.readUnsignedByte()!=0x53||r.readUnsignedByte()!=0xef)return false;
            r.seek(1024+104);
            return r.readLong()==0x3c22aae30aab4e16L&&r.readLong()==0x938920d7c3aeeb01L;
        }
    }
    void prepare() throws IOException {
        handle=new RandomAccessFile(path("session.lock"),"rw");
        lock=handle.getChannel().tryLock();
        if(lock==null)throw new Problem("Linux is already running. Wait for it to close.");
        if(dir.getUsableSpace()<(24L<<20))throw new Problem("Free some space on this phone before starting Linux.");
        extract(firmware,Images.SBI,Images.SBI_BYTES,false);
        extract(kernel,Images.LINUX,Images.LINUX_BYTES,false);
        extract(rom,Images.ROM,Images.ROM_BYTES,false);
        if(!home.exists()){
            if(created.exists())throw new Problem("Your previous disk is missing. No replacement was created.");
            extract(home,Images.STORE,Images.STORE_BYTES,true);
        }
        if(!isHome(home))throw new Problem("Can't verify the existing Linux disk. It has been preserved.");
        if(!created.exists()){
            if(!created.createNewFile())throw new Problem("Could not save the installation record.");
            directorySync();
        }
    }
    void sync() throws IOException {
        try{
            FileDescriptor fd=Os.open(home.getAbsolutePath(),OsConstants.O_RDWR|OsConstants.O_CLOEXEC|OsConstants.O_NOFOLLOW,0);
            try{Os.fsync(fd);}finally{Os.close(fd);}
        }catch(ErrnoException e){throw new Problem("Could not sync the home disk.");}
        directorySync();
    }
    @Override public void close(){
        try{if(lock!=null)lock.release();}catch(IOException ignored){}
        try{if(handle!=null)handle.close();}catch(IOException ignored){}
        lock=null;handle=null;
    }
}
