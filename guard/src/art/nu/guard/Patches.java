// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import android.content.SharedPreferences;
import android.os.Build;
import art.nu.policy.Rules;
import java.io.*;
import java.util.*;
import java.util.concurrent.TimeUnit;
import java.net.*;
import javax.net.ssl.HttpsURLConnection;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import static art.nu.guard.Catalog.need;

/** Same-branch, authenticated engine-library updates. Android installs every
 * executable and verifier as part of the signed app. The updater does not load
 * arbitrary commands, certificates, Java classes or maintainer scripts. */
final class Patches {
    static final String SITE="https://packages.termux.dev/apt/termux-main/";
    static final String DIST="dists/stable/";
    static final long HOUR=3600000L;
    static final String[] MEMBERS={"Release.asc","Packages","engine.deb"};
    private final Engine e;
    private final SharedPreferences p;
    private final File root;
    private final String arch;
    private static volatile Boot cached;
    Patches(Engine engine)throws IOException{
        e=engine;p=e.prefs;
        String abi=Build.SUPPORTED_64_BIT_ABIS.length>0?Build.SUPPORTED_64_BIT_ABIS[0]:"";
        arch=abi.equals("arm64-v8a")?"aarch64":abi;
        Catalog.abi(arch);
        root=dir(anchor(e.base),"engine-updates");
    }
    static final class Boot {
        final File slot;
        final Catalog.Entry item;
        final SortedMap<String,String> digests;
        Boot(File parent,Catalog.Entry entry,SortedMap<String,String> values){slot=parent;item=entry;digests=values;}
        void check()throws Exception{
            File folder=path(slot,"lib");
            String[] files=folder.list();
            need(files!=null&&files.length==3&&digests.size()==3,"Engine contents changed");
            for(String key:Catalog.LIBS){
                File part=path(folder,key);
                need(part.isFile()&&part.length()<=36*Catalog.M&&!part.canWrite()&&Catalog.sha(part).equals(digests.get(key)),
                        "Active scanner verification failed");
            }
        }
        void use(Engine e)throws Exception{
            check();
            e.module=path(slot,"lib");e.active=item.version;e.release=item.engine;
        }
    }
    static File anchor(File base)throws IOException{
        need(base.isDirectory()&&!Files.isSymbolicLink(base.toPath()),"Unexpected private storage link");
        return base.getCanonicalFile();
    }
    static File path(File parent,String name)throws IOException{
        // Android may return /data/user/0 for the system-owned private
        // directory while the kernel resolves that alias as /data/data.
        // Resolve only the approved anchor. Each child must be an ordinary
        // single path component with no aliases or symbolic links.
        need(!name.isEmpty()&&!name.equals(".")&&!name.equals("..")&&name.indexOf('/')<0,"Bad engine component");
        File f=new File(parent,name);
        need(f.equals(f.getCanonicalFile())&&!Files.isSymbolicLink(f.toPath())&&f.getParentFile().equals(parent),"Unexpected engine path");
        return f;
    }
    static File dir(File parent,String name)throws IOException{
        File f=path(parent,name);need(f.isDirectory()||f.mkdir(),"Private engine storage unavailable");return f;
    }
    static void remove(File place,String leaf)throws IOException{
        File f=path(place,leaf);if(f.exists())need(f.isFile()&&f.delete(),"Engine file cleanup failed");
    }
    static void clear(File slot)throws IOException{
        for(String name:MEMBERS)remove(slot,name);
        File folder=dir(slot,"lib");
        for(String k:Catalog.LIBS)remove(folder,k);
        need(folder.list()!=null&&folder.list().length==0,"Unexpected engine files");
    }
    static long now(){return System.currentTimeMillis();}
    private void download(String endpoint,File dest,int max)throws Exception{
        e.check();
        URL url=new URL(SITE+endpoint);
        need(url.getProtocol().equals("https")&&url.getHost().equals("packages.termux.dev")&&
             url.getPort()==-1&&url.getQuery()==null&&url.getRef()==null&&!endpoint.contains(".."),"Unexpected update URL");
        HttpsURLConnection con=(HttpsURLConnection)url.openConnection();
        e.online=con;
        try{
            con.setInstanceFollowRedirects(false);con.setConnectTimeout(18000);con.setReadTimeout(30000);
            con.setUseCaches(false);
            con.setRequestProperty("User-Agent","nu-Guard/0.3 (Android; ClamAV engine maintenance)");
            con.setRequestProperty("Accept-Encoding","identity");
            con.setRequestProperty("Cache-Control","no-cache");
            need(con.getResponseCode()==200&&con.getURL().toString().equals(url.toString()),"Engine repository unavailable");
            long advertised=con.getContentLengthLong();
            need(advertised<0||advertised<=max,"Engine download too large");
            long started=android.os.SystemClock.elapsedRealtime();
            need(dest.createNewFile(),"Duplicate engine download");
            int total=0;
            try(InputStream in=new BufferedInputStream(con.getInputStream());FileOutputStream out=new FileOutputStream(dest)){
                byte[] buf=new byte[65536];int n;
                while((n=in.read(buf))!=-1){
                    e.check();total+=n;
                    need(total<=max&&android.os.SystemClock.elapsedRealtime()-started<120000,"Engine download limit");
                    out.write(buf,0,n);
                }
                out.getFD().sync();
            }
            need(total>0&&(advertised<0||advertised==total)&&dest.setReadOnly(),"Incomplete engine download");
        }finally{e.online=null;con.disconnect();}
    }
    private Catalog.Release authenticate(File asc,boolean online)throws Exception{
        need(asc.isFile()&&asc.length()>0&&asc.length()<=262144,"Missing engine metadata");
        File trust=path(root,"publisher.gpg");
        e.asset("termux-autobuilds.gpg",trust,Catalog.TRUST);
        need(Catalog.sha(trust).equals(Catalog.TRUST),"Unrecognized engine key");
        File text=path(root,"verified.txt");
        remove(root,"verified.txt");
        try{
            Engine.Run result=e.call("gpgv",Arrays.asList("--keyring",trust.toString(),"--status-fd","2","--output",text.toString(),asc.toString()),30,null);
            Catalog.signature(result.code,result.log);
            need(text.isFile()&&text.length()<=262144,"Missing authenticated release");
            return Catalog.release(new String(Files.readAllBytes(text.toPath()),StandardCharsets.UTF_8),arch,
                    now(),online?p.getLong("engine-high-time",0):0,online);
        }finally{remove(root,"verified.txt");}
    }
    private Boot libraries(File slot,Catalog.Entry item,boolean compare)throws Exception{
        File payload=path(root,"payload.xz");remove(root,"payload.xz");
        try{
            e.check();
            LibraryPack.payload(path(slot,"engine.deb"),item,payload);
            File lib=dir(slot,"lib");
            ProcessBuilder builder=e.executable("xz",Arrays.asList("--decompress","--stdout","--memlimit-decompress=64MiB","--",payload.getPath()));
            builder.redirectErrorStream(false);
            Process process=builder.start();e.process=process;
            Thread deadline=new Thread(()->{
                try{if(!process.waitFor(90,TimeUnit.SECONDS))process.destroyForcibly();}catch(InterruptedException ignored){}
            },"nu-xz-watch");
            deadline.setDaemon(true);deadline.start();
            try(InputStream input=process.getInputStream()){
                process.getOutputStream().close();
                SortedMap<String,String> check=LibraryPack.unpack(input,arch,lib,compare);
                e.check();
                need(process.waitFor(4,TimeUnit.SECONDS)&&process.exitValue()==0,"Cannot unpack verified engine");
                return new Boot(slot,item,check);
            }finally{
                deadline.interrupt();
                if(process.isAlive())process.destroyForcibly();
                e.process=null;
            }
        }finally{remove(root,"payload.xz");}
    }
    private File slot(String key)throws IOException{
        need("a".equals(key)||"b".equals(key),"Unknown engine slot");return dir(root,key);
    }
    private String floor(){return p.getString("engine-high-version",Catalog.BASE);}
    private String highest()throws Exception{return p.getString("engine-high-sha",Catalog.BASE_SHA[Catalog.abi(arch)]);}
    // All callers on Android run on Engine.queue. Re-authenticate the signed proof,
    // re-derive library hashes on cold start and check the files on every activation.
    void restore()throws Exception{
        String old=p.getString("engine-slot","");
        e.useSeed();
        if(old.isEmpty())return;
        try{
            File folder=slot(old);
            Boot candidate=cached;
            if(candidate==null||!candidate.slot.equals(folder)||!candidate.item.sha.equals(highest())){
                Catalog.Release sign=authenticate(path(folder,"Release.asc"),false);
                Catalog.Entry item=Catalog.packages(path(folder,"Packages"),sign,arch);
                need(item.version.equals(floor())&&item.sha.equals(highest()),"Installed engine no longer matches the trusted version");
                candidate=libraries(folder,item,true);
            }
            candidate.use(e);
            cached=candidate;
        }catch(Exception failure){
            e.check();
            e.useSeed();cached=null;
            need(p.edit().putBoolean("engine-repair",true).putString("engine-failure","Engine verification failed. Bundled protection is active.")
                .remove("engine-ok").putString("engine-active",Catalog.BASE).commit(),"Unable to record engine recovery");
        }
    }
    static long age(long last,long now){return last<=0||last>now?-1:(now-last)/1000;}
    static boolean current(SharedPreferences p,long now){
        long age=age(p.getLong("engine-ok",0),now);
        return !p.getBoolean("engine-repair",false)&&p.getString("engine-failure","").isEmpty()&&age>=0&&age<48*3600&&
               p.getLong("engine-ok",0)>=p.getLong("engine-attempt",0);
    }
    private void commit(Catalog.Release sign,Catalog.Entry item,String flag)throws IOException{
        need(p.edit().putString("engine-high-version",item.version).putString("engine-high-sha",item.sha)
            .putLong("engine-high-time",sign.time).putLong("engine-ok",now()).putString("engine-active",item.version)
            .putString("engine-slot",flag).remove("engine-failure").remove("engine-repair")
            .putString("revision",e.databaseRevision(e.stamp().version)).commit(),"Could not save engine status");
    }
    private void trial()throws Exception{
        e.version();
        File conf=Session.configuration(e,ScanMode.STANDARD,new File(e.base,"local.sock"));
        for(String tool:new String[]{"clamd","freshclam"}){
            File config=tool.equals("clamd")?conf:new File(e.base,"freshclam.conf");
            Engine.Run r=e.call(tool,Arrays.asList("--config-file="+config,"--version"),60,null);
            need(r.code==0&&r.log.contains("ClamAV "+e.release),"Engine client version mismatch");
        }
        Engine.Run r=e.inspect(Collections.emptyList(),"nu_ Guard engine startup test.\n".getBytes(StandardCharsets.US_ASCII),160);
        Engine.Verdict control=Engine.result(r,1,Collections.emptyMap());
        // clamscan counts both the input stream and its decoded member on
        // some releases. Require actual work, an active database and zero gaps.
        need(r.code==0&&control.scanned>=1&&control.matches==0&&control.unreadable==0&&
             Engine.metric(r.log,"Known viruses",0)>0&&r.log.contains("Engine version: "+e.release),
             "New scanner failed its control scan");
        e.check();
    }
    String update()throws Exception{
        e.check();
        String key=p.getString("engine-slot","");
        need(key.isEmpty()||key.equals("a")||key.equals("b"),"Unknown active engine slot");
        String next="a".equals(key)?"b":"a";
        File folder=slot(next);
        File previous=e.module;String release=e.release,active=e.active;
        boolean kept=false;
        String where="connection";
        try{
            need(p.edit().putLong("engine-attempt",now()).commit(),"Cannot record engine attempt");
            need(root.getUsableSpace()>384L*Catalog.M,"Free 384 MiB to update the engine");
            clear(folder);
            File meta=path(folder,MEMBERS[0]),index=path(folder,MEMBERS[1]);
            download(DIST+"InRelease",meta,262144);
            where="publisher signature or date";
            Catalog.Release sign=authenticate(meta,true);
            where="index download";
            download(DIST+Catalog.filename(arch),index,sign.size);
            where="signed index";
            Catalog.Entry item=Catalog.packages(index,sign,arch);
            where="compatibility or rollback check";
            item.allowed(floor(),highest());
            int verdict=Rules.evaluate(e.app,"Engine","authentic",true,"compatible",true,"active",Catalog.rank(floor()),
                    "offered",Catalog.rank(item.version),"bootstrap",previous==null||p.getBoolean("engine-repair",false));
            if(verdict==0&&previous!=null&&active.equals(item.version)){
                e.version();commit(sign,item,key);
                return "Engine confirmed · "+item.version;
            }
            need(verdict==1,"Engine policy stopped this update");
            where="package download";
            download(item.file,path(folder,MEMBERS[2]),item.size);
            where="signed library check";
            Boot candidate=libraries(folder,item,false);
            where="scanner self-test";
            candidate.use(e);
            trial();
            e.check();
            where="saving the result";
            commit(sign,item,next);
            kept=true;cached=candidate;
            return (previous==null?"Engine verified and activated · ":"Engine updated · ")+item.version;
        }catch(Exception x){
            e.module=previous;e.release=release;e.active=active;
            String message="Engine check stopped at "+where+". Previous protection retained.";
            if(!e.cancelled)p.edit().putString("engine-failure",message).commit();
            e.check();
            throw new IOException(message,x);
        }finally{
            if(!kept){
                try{clear(folder);}catch(IOException ignored){}
            }
        }
    }
}
