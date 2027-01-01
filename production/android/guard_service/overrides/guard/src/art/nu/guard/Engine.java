// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import android.content.*;
import art.nu.policy.Rules;
import android.content.pm.*;
import android.os.Build;
import android.os.BatteryManager;
import android.net.Uri;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.regex.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.nio.file.*;
import java.util.function.Consumer;

/** Private fixed executables from the signed APK. Data and executable search paths are disjoint. */
final class Engine {
    static final ExecutorService queue=Executors.newSingleThreadExecutor();
    static final String VERSION="1.5.5";
    static final int SEED=28226;
    static final String[] DB={"main","daily","bytecode"};
    static final String[] EXPECTED={
        "0b2182d229f46981ec8f535382222f7c9dfdd656b250ad47988b910a8d302365",
        "398f9379d0092ded2c897b599b0868c191309863caac9738d17dadf2b3edbda4",
        "6d4aa01f219e988060fc419f495d07f27e0cdf1a2cccc065971da922c76f7ffb"};
    static final long FILE_LIMIT=256L*1024*1024;
    volatile String pauseReason="";
    static final long LONG_RUN_LIMIT=3*Refresh.HOUR;
    static String readiness(boolean charging,boolean warm,boolean memory,long disk){
        if(!charging)return "Connect power to use an extended scan.";
        if(warm)return "Let the phone cool down before continuing.";
        if(!memory)return "Close other apps and try again when more memory is available.";
        if(disk<2048*Components.M)return "Free at least 2 GiB of storage for an extended scan.";
        return "";
    }
    int scanPower(int plugged,int status,int level,int scale,int temperature)throws IOException{
        int supported=BatteryManager.BATTERY_PLUGGED_AC|BatteryManager.BATTERY_PLUGGED_USB|BatteryManager.BATTERY_PLUGGED_WIRELESS|8;
        boolean external=plugged>0&&(plugged&supported)!=0;
        boolean charging=status==BatteryManager.BATTERY_STATUS_CHARGING||status==BatteryManager.BATTERY_STATUS_FULL;
        int percent=scale>0&&level>=0&&level<=scale?(int)(100L*level/scale):-1;
        return Rules.evaluate(app,"ScanPower","plugged",external,"charging",charging,
            "percent",percent,"temperature",temperature);
    }
    String readiness(boolean starting,ScanMode mode){
        // Inspect Android's current battery broadcast. isCharging() may lag a USB
        // connection. A cable by itself is insufficient, including on a full battery.
        Intent state=app.registerReceiver(null,new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        if(state==null)return "Cannot confirm charging. Try again when Android reports battery status.";
        int temp=state.getIntExtra(BatteryManager.EXTRA_TEMPERATURE,-1);
        int permit;
        try{
            permit=scanPower(state.getIntExtra(BatteryManager.EXTRA_PLUGGED,0),
                state.getIntExtra(BatteryManager.EXTRA_STATUS,BatteryManager.BATTERY_STATUS_UNKNOWN),
                state.getIntExtra(BatteryManager.EXTRA_LEVEL,-1),state.getIntExtra(BatteryManager.EXTRA_SCALE,0),temp);
        }catch(IOException failure){return "Cannot check the scan power policy.";}
        if(permit==2)return "Charge to at least 25% for an extended scan.";
        if(permit==3)return "Let the battery cool down before continuing.";
        android.os.PowerManager power=app.getSystemService(android.os.PowerManager.class);
        android.app.ActivityManager am=app.getSystemService(android.app.ActivityManager.class);
        android.app.ActivityManager.MemoryInfo info=new android.app.ActivityManager.MemoryInfo();
        if(am!=null)am.getMemoryInfo(info);
        boolean warm=Build.VERSION.SDK_INT>=29&&power!=null&&power.getCurrentThermalStatus()>=android.os.PowerManager.THERMAL_STATUS_MODERATE;
        boolean memory=am!=null&&!info.lowMemory&&info.availMem>=(starting?2560:1024)*Components.M;
        long space=base.getUsableSpace();
        String common=readiness(permit==1,warm,memory,space);
        if(mode!=ScanMode.LARGE||!common.isEmpty())return common;
        return ScanMode.largeResources(starting,info.availMem,space,temp);
    }
    final Context app;
    final File base,db,temp,ca,certs;
    final SharedPreferences prefs;
    volatile Process process;
    volatile java.net.HttpURLConnection online;
    File module;
    String active=Catalog.BASE,release=VERSION;
    void useSeed(){module=null;release=VERSION;active=Catalog.BASE;}
    volatile boolean cancelled;
    String last="";
    Engine(Context c){
        app=c.getApplicationContext();base=app.getNoBackupFilesDir();
        db=new File(base,"definitions");temp=new File(app.getCacheDir(),"scan");
        prefs=app.getSharedPreferences("guard",Context.MODE_PRIVATE);
        ca=new File(base,"ca.pem");certs=new File(base,"certs");
    }
    static void need(boolean good,String reason) throws IOException{if(!good)throw new IOException(reason);}
    void cancel(){cancelled=true;java.net.HttpURLConnection link=online;if(link!=null)link.disconnect();Process p=process;if(p!=null)p.destroyForcibly();}
    void check()throws InterruptedException{if(cancelled||Thread.currentThread().isInterrupted())throw new InterruptedException("Stopped");}
    static String hex(byte[] b){
        StringBuilder text=new StringBuilder();for(byte x:b)text.append(String.format(Locale.ROOT,"%02x",x&255));return text.toString();
    }
    static final class Run {
        final int code;final String log;
        Run(int code,String text){this.code=code;log=text;}
        public String toString(){return code+" "+log;}
    }
    ProcessBuilder executable(String command,List<String> args) throws Exception{
        check();
        boolean verifier=command.equals("gpgv")||command.equals("xz");
        if(!verifier&&!Arrays.asList("clamscan","freshclam","sigtool","clamd").contains(command))throw new IllegalArgumentException("Invalid tool");
        ApplicationInfo info=app.getApplicationInfo();
        File exec=new File(info.nativeLibraryDir,"libnu_"+command+".so");
        need(exec.canExecute(),"Native tool unavailable");
        List<String> argv=new ArrayList<>();argv.add(exec.getAbsolutePath());if(!command.equals("clamd")&&!verifier)argv.add("--cvdcertsdir="+certs);argv.addAll(args);
        ProcessBuilder p=new ProcessBuilder(argv);p.redirectErrorStream(true);p.directory(base);
        String abi=android.os.Process.is64Bit()?Build.SUPPORTED_64_BIT_ABIS[0]:"unsupported";
        Map<String,String> env=p.environment();
        env.clear();
        env.put("HOME",base.getAbsolutePath());env.put("TMPDIR",temp.getAbsolutePath());
        env.put("PATH","/system/bin");env.put("ANDROID_ROOT","/system");env.put("ANDROID_DATA","/data");
        env.put("LANG","C");env.put("LC_ALL","C");
        // No fallback between active and bundled engines. Only the signed
        // APK provides helpers and runtime dependencies to gpgv and xz.
        String support=info.sourceDir+"!/assets/runtime/"+abi+":"+info.nativeLibraryDir;
        String lib=module==null?info.sourceDir+"!/assets/engine/"+abi:module.getAbsolutePath();
        env.put("LD_LIBRARY_PATH",verifier?support:lib+":"+support);
        if(command.equals("gpgv"))env.put("GNUPGHOME",Patches.dir(Patches.anchor(base),"verification").getAbsolutePath());
        // FreshClam tests a candidate database in another LibClamAV context.
        // That context can be initialized before the command line overrides apply.
        if(!verifier)env.put("CVD_CERTS_DIR",certs.getAbsolutePath());
        env.put("SSL_CERT_FILE",ca.getAbsolutePath());env.put("CURL_CA_BUNDLE",ca.getAbsolutePath());
        env.put("SSL_CERT_DIR","/system/etc/security/cacerts");
        return p;
    }
    Run call(String command,List<String> args,int seconds,byte[] input) throws Exception{
        ProcessBuilder p=executable(command,args);
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        Process task=p.start();process=task;
        Thread drain=new Thread(()->{
            try(InputStream pipe=task.getInputStream()){
                byte[] b=new byte[4096];int read;
                while((read=pipe.read(b))!=-1)if(bytes.size()<196608)bytes.write(b,0,read);
            }catch(IOException ignored){}
        },"nu-guard-result");
        drain.start();
        try{
            check();
            try(OutputStream s=task.getOutputStream()){if(input!=null)s.write(input);}
            if(!task.waitFor(seconds,TimeUnit.SECONDS)){
                if(command.equals("sigtool"))throw new java.util.concurrent.TimeoutException();
                throw new IOException("Time limit reached. Try a smaller scan.");
            }
            drain.join(2500);check();last=bytes.toString("UTF-8");
            return new Run(task.exitValue(),last);
        }finally{
            if(task.isAlive())task.destroyForcibly();
            process=null;
        }
    }
    void asset(String name,File to,String hash)throws Exception{
        File part=new File(to.getParentFile(),to.getName()+".new");
        MessageDigest sha=MessageDigest.getInstance("SHA-256");
        try{
            try(InputStream raw=app.getAssets().open(name);FileOutputStream stream=new FileOutputStream(part)){
                byte[] data=new byte[131072];int n;
                while((n=raw.read(data))!=-1){
                    check();stream.write(data,0,n);sha.update(data,0,n);
                }
                stream.getFD().sync();
            }
            need(hash==null||hash.equals(hex(sha.digest())),"Built-in signature pack failed verification");
            need(part.renameTo(to),"Private storage unavailable");
        }finally{if(part.exists())part.delete();}
    }
    void setup() throws Exception{
        check();
        need(db.isDirectory()||db.mkdirs(),"Signature storage unavailable");
        need(temp.isDirectory()||temp.mkdirs(),"Scanner storage unavailable");
        for(File f:Objects.requireNonNull(temp.listFiles()))if(f.isFile())f.delete();
        need(certs.isDirectory()||certs.mkdirs(),"Cannot prepare certificate directory");
        asset("clamav.crt",new File(certs,"clamav.crt"),"60200e4b4b1b1b7257bb4550487aeb142034341f3300a8526e77a3134a940e9d");
        asset("ca.pem",ca,null);
        File config=new File(base,"freshclam.conf");
        String text="DatabaseDirectory "+db.getAbsolutePath()+"\nCVDCertsDirectory "+certs.getAbsolutePath()+"\nDatabaseMirror database.clamav.net\n"+
                    "Checks 6\nScriptedUpdates yes\nTestDatabases yes\nMaxAttempts 2\nConnectTimeout 20\nReceiveTimeout 100\n";
        try(FileOutputStream s=new FileOutputStream(config)){s.write(text.getBytes(StandardCharsets.US_ASCII));}
        for(int i=0;i<DB.length;i++){
            File f=new File(db,DB[i]+".cvd");
            if(!f.isFile()&&!new File(db,DB[i]+".cld").isFile()){
                asset(f.getName(),f,EXPECTED[i]);
            }
        }
        new Patches(this).restore();
        Stamp stamp=stamp();
        if(stamp.version<SEED){
            // Preserve a newer FreshClam database across app upgrades. Only promote an authenticated seed.
            File current=new File(db,"daily.cvd"),delta=new File(db,"daily.cld");
            asset("daily.cvd",current,EXPECTED[1]);
            if(delta.isFile()){
                File previous=new File(base,"daily.previous");
                need(delta.renameTo(previous),"Cannot archive superseded daily definitions");
            }
            stamp=stamp();
        }
        need(stamp.version>=SEED,"Daily definitions unavailable");
        SharedPreferences.Editor change=prefs.edit();
        String currentRevision=databaseRevision(stamp.version);
        change.putString("revision",currentRevision).putString("engine-active",active);
        if(stamp.version!=prefs.getInt("daily",0)||!currentRevision.equals(prefs.getString("revision",previous(prefs)))){
            change.remove("confirmed").remove("attempt");
        }
        change.putInt("daily",stamp.version).putLong("published",stamp.time).apply();
    }
    static final class Stamp {int version=0;long time=0;}
    static String revision(int main,int daily,int bytecode){
        // 0.2.0 through 0.2.2 shipped a known main/bytecode pair. Only that pair
        // can use the existing daily-based keys. Changes to any feed invalidate them.
        return VERSION+"/"+daily+"/"+(main==63&&bytecode==339?"":"m"+main+"/b"+bytecode+"/");
    }
    static String previous(SharedPreferences p){
        return revision(63,p.getInt("daily",0),339);
    }
    static boolean coverageExpired(SharedPreferences p){
        int feed=p.getInt("apps-feed",0);
        return feed>0&&(feed!=p.getInt("daily",0)||
            !p.getString("apps-revision",revision(63,feed,339)).equals(p.getString("revision",previous(p))));
    }
    String databaseRevision(int daily)throws IOException{
        int main=stamp("main").version,code=stamp("bytecode").version;
        need(main>0&&code>0&&daily>=SEED,"The local definition set is incomplete.");
        return active.equals(Catalog.BASE)?revision(main,daily,code):active+"/"+daily+"/m"+main+"/b"+code+"/";
    }
    Stamp stamp(){return stamp("daily");}
    private Stamp stamp(String group){
        Stamp s=new Stamp();
        for(String ext:new String[]{"cld","cvd"}){
            File f=new File(db,group+"."+ext);
            if(!f.isFile())continue;
            try(DataInputStream stream=new DataInputStream(new FileInputStream(f))){
                byte[] head=new byte[512];stream.readFully(head);
                String[] parts=new String(head,StandardCharsets.US_ASCII).trim().split(":");
                if(!"ClamAV-VDB".equals(parts[0])||parts.length<9)continue;
                int v=Integer.parseInt(parts[2]);long when=Long.parseLong(parts[8].trim())*1000L;
                if(v>s.version){s.version=v;s.time=when;}
            }catch(IOException|RuntimeException ignored){}
        }
        return s;
    }
    String version()throws Exception{
        Run r=call("clamscan",Arrays.asList("--version","--database="+db),30,null);
        need(r.code==0&&Pattern.compile("ClamAV "+Pattern.quote(release)+"(?:[/ \\r\\n]|$)").matcher(r.log).find(),"Cannot load current ClamAV");return r.log.trim();
    }
    static int verificationPolicy(android.content.Context app,boolean cvd,boolean cld,long bytes)throws IOException{
        return Rules.evaluate(app,"Database","exclusive",cvd!=cld,"cld",cld,"large",bytes>48L*1024*1024,"medium",bytes>4L*1024*1024);
    }
    static int verificationSeconds(int action)throws IOException{
        if(action==1)return 90;
        if(action==2)return 150;
        if(action==3)return 240;
        throw new IOException("Cannot select a signed database to verify.");
    }
    String verifySeeds()throws Exception{
        StringBuilder result=new StringBuilder();
        for(String group:DB){
            check();
            File f=new File(db,group+".cvd"),local=new File(db,group+".cld");
            need((!f.exists()||f.isFile()&&f.length()>0) && (!local.exists()||local.isFile()&&local.length()>0),
                "Missing or empty "+group+" data. Check for updates.");
            int action=verificationPolicy(app,f.isFile(),local.isFile(),f.length());
            if(action==4){
                result.append(group).append(" uses an incremental update (CLD). No full CVD signature to check. ");
                continue;
            }
            need(action!=0,"Cannot identify one active "+group+" database. Check for updates.");
            Run r;
            try{r=call("sigtool",Arrays.asList("--info="+f),verificationSeconds(action),null);}
            catch(java.util.concurrent.TimeoutException timeout){
                check();
                throw new IOException("Verification of "+group+" timed out. Let storage activity finish and try Check engine again.",timeout);
            }
            need(r.code==0&&r.log.contains("Verification OK"),"Could not verify "+group);
            result.append(group).append(" verified. ");
        }
        return result.toString();
    }
    String update()throws Exception{
        setup();return maintain(3);
    }
    int due()throws Exception{
        long now=System.currentTimeMillis();
        return Rules.evaluate(app,"NextCheck","feed_enabled",prefs.getBoolean("auto",true),
            "feed_age",Patches.age(prefs.getLong("attempt",0),now),"feed_interval",prefs.getLong("attempt",0)>prefs.getLong("confirmed",0)?7200:21600,
            "engine_enabled",prefs.getBoolean("engine-auto",true),
            "engine_age",Patches.age(prefs.getLong("engine-attempt",0),now),"engine_interval",prefs.getLong("engine-attempt",0)>prefs.getLong("engine-ok",0)?14400:86400);
    }
    // A failure in either channel must never prevent an attempt on the other one.
    String maintain(int mask)throws Exception{
        need(mask>=0&&mask<=3,"Unexpected update plan");
        StringBuilder text=new StringBuilder();Exception issue=null;
        if((mask&2)!=0){
            try{text.append(new Patches(this).update());}
            catch(Exception x){check();issue=x;text.append("Engine check needs attention.");}
        }
        check();
        if((mask&1)!=0){
            if(text.length()>0)text.append("\n");
            try{text.append(definitions());}
            catch(Exception x){check();if(issue==null)issue=x;text.append(prefs.getString("feed-failure","Definition update needs attention."));}
        }
        if(issue!=null)throw new IOException(text.toString(),issue);
        return text.toString();
    }
    static String feedFailure(String log){
        String lower=log.toLowerCase(Locale.ROOT);
        if(lower.contains("invalid certs directory")||lower.contains("code-signature verifier"))
            return "Signing certificate unavailable. Update nu_ Guard.";
        if(lower.contains("429")||lower.contains("cool-down")||lower.contains("rate limited"))
            return "Update service busy. Wait for the next automatic check.";
        if(lower.contains("403 forbidden")||lower.contains("http 403"))
            return "Update service declined the request. Check the engine.";
        if(lower.contains("database test failed")||lower.contains("verification failed")||lower.contains("invalid digital signature"))
            return "Definitions failed verification. Check Update history.";
        if(lower.contains("certificate verify failed")||lower.contains("ssl certificate"))
            return "Update connection could not be verified. Check the date and network.";
        if(lower.contains("no space left"))return "Free up storage to update definitions.";
        return "Definitions unavailable. Check your connection or try later.";
    }
    String definitions()throws Exception{
        long now=System.currentTimeMillis();
        prefs.edit().putLong("attempt",now).putString("feed-failure","Last definition check did not finish.").apply();
        int before=stamp().version;
        Run r=call("freshclam",Arrays.asList("--config-file="+new File(base,"freshclam.conf"),"--stdout"),390,null);
        if(r.log.contains("installation is OUTDATED")||r.log.contains("OUTDATED!"))prefs.edit().putBoolean("outdated",true).apply();
        if(r.code!=0){
            String reason=feedFailure(r.log);
            prefs.edit().putString("feed-failure",reason).apply();
            throw new IOException(reason);
        }
        Stamp stamp=stamp();
        need(stamp.version>=before&&stamp.version>=prefs.getInt("daily",SEED)&&stamp.time>0
                &&stamp.time<=System.currentTimeMillis()+300000L,"Daily version cannot be confirmed");
        prefs.edit().putString("revision",databaseRevision(stamp.version)).putLong("confirmed",System.currentTimeMillis()).putLong("published",stamp.time).putInt("daily",stamp.version)
            .putBoolean("outdated",r.log.contains("OUTDATED")).remove("feed-failure").apply();
        return "Update confirmed · daily "+stamp.version;
    }
    static String amount(long value,String one,String many){return value+" "+(value==1?one:many);}
    static final class Verdict {
        final int matches,unreadable,scanned,complete,total;final String text;
        Verdict(int count,int errors,int scanned,String text){this(count,errors,scanned,text,-1,-1);}
        Verdict(int count,int errors,int scanned,String text,int complete,int total){
            matches=count;unreadable=errors;this.scanned=scanned;this.text=text;this.complete=complete;this.total=total;
        }
    }
    Run inspect(List<File> files,byte[] input,int timeout) throws Exception{
        List<String> command=new ArrayList<>(Arrays.asList("--database="+db,"--stdout","--tempdir="+temp,
            "--official-db-only=yes","--max-filesize=256M","--max-scansize=512M","--max-scantime=100000",
            "--max-recursion=17","--max-files=10000","--alert-exceeds-max=yes","--alert-encrypted=yes","--infected"));
        if(input!=null)command.add("-");
        else for(File f:files){need(f.isAbsolute()&&f.isFile()&&f.canRead(),"App file unavailable");command.add(f.getAbsolutePath());}
        need(input!=null||files.size()>0,"Nothing selected");
        return call("clamscan",command,timeout,input);
    }
    static int metric(String s,String key,int fallback){
        Matcher m=Pattern.compile("(?m)^"+Pattern.quote(key)+":\\s*(\\d+)").matcher(s);
        return m.find()?Integer.parseInt(m.group(1)):fallback;
    }
    static Verdict result(Run r,int count,Map<String,String> labels)throws IOException{
        need(r.code==0||r.code==1,"Scan did not complete. Retry with fewer files.");
        int scanned=metric(r.log,"Scanned files",0),hits=metric(r.log,"Infected files",0);
        int errors=Math.max(Math.max(0,count-scanned),metric(r.log,"Total errors",0));
        int matches=0,partial=0;
        StringBuilder detail=new StringBuilder();
        for(String s:r.log.split("\n")){
            if(!s.endsWith(" FOUND"))continue;
            int k=s.lastIndexOf(": ");if(k<0)continue;
            String name=labels.get(s.substring(0,k));String rule=s.substring(k+2,s.length()-6);
            if(rule.contains("Heuristics.Limits.")||rule.contains("Heuristics.Encrypted."))partial++;else matches++;
            if(detail.length()<1700)detail.append("\n").append(name==null?"File":name).append("  ·  ").append(rule);
        }
        errors+=partial;
        if(hits>matches+partial)errors+=hits-matches-partial;
        if(r.code==1&&hits==0)errors++;
        if(r.log.contains(" ERROR")||r.log.contains("WARNING: Can't")||r.log.contains("ERROR:"))errors=Math.max(errors,1);
        String head=matches>0?"Potential threat detected":errors>0?"Scan incomplete":"No known threats detected";
        String message=head+"\n"+amount(Math.min(scanned,count),"file checked","files checked")+"  ·  "+amount(matches,"match","matches")+"  ·  "+errors+" incomplete"+detail;
        if(matches>0)message+="\nAvoid opening the file. Check its source and review the app in Android settings. Nothing was removed.";
        return new Verdict(matches,errors,scanned,message);
    }
    Verdict document(Uri uri)throws Exception{
        need(ContentResolver.SCHEME_CONTENT.equals(uri.getScheme()),"Choose a file using the document picker");
        setup();File sample=File.createTempFile("selection-",".data",temp);
        try{
            long total=0;
            try(InputStream input=app.getContentResolver().openInputStream(uri);OutputStream out=new FileOutputStream(sample)){
                need(input!=null,"Cannot read selection");
                byte[] buffer=new byte[65536];int n;
                while((n=input.read(buffer))!=-1){
                    check();total+=n;need(total<=FILE_LIMIT,"Selected file exceeds the 256 MiB limit");
                    out.write(buffer,0,n);
                }
            }
            need(total>0,"Selected file is empty");
            return result(inspect(Collections.singletonList(sample),null,190),1,Collections.emptyMap());
        } finally {sample.delete();}
    }
    Verdict apps(boolean background,Consumer<String> progress)throws Exception{
        return apps(background,ScanMode.STANDARD,progress);
    }
    Verdict apps(boolean background,ScanMode mode,Consumer<String> progress)throws Exception{
        mode.allow(background);
        boolean extended=mode.manual();
        check();
        if(extended){
            String reason=readiness(true,mode);need(reason.isEmpty(),reason);
        }
        // An abrupt process exit must never leave the preceding scan looking current.
        need(prefs.edit().putBoolean("apps-partial",true).putLong("apps-start",System.currentTimeMillis())
                .remove("apps-progress").remove("apps-planned").commit(),
                "Cannot save app scan status.");
        setup();
        PackageManager pm=app.getPackageManager();
        Set<String> seen=new HashSet<>();List<File> files=new ArrayList<>();
        Map<String,String> labels=new HashMap<>();
        Map<File,String> keys=new HashMap<>(),revisions=new HashMap<>();
        int skipped=0,unchanged=0;
        String prefix=databaseRevision(stamp().version);
        long now=System.currentTimeMillis();
        Set<String> liveKeys=new HashSet<>();
        Map<File,Long> previous=new HashMap<>();
        for(ResolveInfo ri:pm.queryIntentActivities(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER),0)){
            ApplicationInfo info=ri.activityInfo.applicationInfo;
            if(!seen.add(info.packageName))continue;
            boolean bundled=info.publicSourceDir!=null && info.publicSourceDir.startsWith("/product/app/Nu_");
            if(Rules.evaluate(app,"PackageScope","self_app",info.packageName.equals(app.getPackageName()),
                  "system",(info.flags&ApplicationInfo.FLAG_SYSTEM)!=0,"included",bundled,
                  "updated",(info.flags&ApplicationInfo.FLAG_UPDATED_SYSTEM_APP)!=0)!=1)continue;
            try{
                long changed=pm.getPackageInfo(info.packageName,0).lastUpdateTime;
                List<String> group=new ArrayList<>();group.add(info.publicSourceDir);
                if(info.splitPublicSourceDirs!=null)Collections.addAll(group,info.splitPublicSourceDirs);
                for(String path:group){
                    if(path==null){skipped++;continue;}
                    File apk=new File(path);
                    if(!apk.isFile()||!apk.canRead()||apk.length()>Components.MAX_APK||apk.length()==0){
                        skipped++;continue;
                    }
                    String key="apk."+hex(MessageDigest.getInstance("SHA-256").digest(path.getBytes(StandardCharsets.UTF_8)));
                    liveKeys.add(key);
                    String rev=prefix+changed+"/"+apk.length()+"/"+apk.lastModified()+"/";
                    String cached=prefs.getString(key,"");
                    long checked=0;
                    try{
                        long at=Long.parseLong(cached.substring(cached.lastIndexOf('/')+1));
                        if(at>0&&at<=now)checked=at;
                    }catch(NumberFormatException ignored){}
                    previous.put(apk,checked);
                    if(cached.startsWith(rev)){
                        try{
                            long age=now-Long.parseLong(cached.substring(rev.length()));
                            if(age>=0&&age<(background?7*24:12)*Refresh.HOUR){unchanged++;continue;}
                        }catch(NumberFormatException ignored){}
                    }
                    files.add(apk);labels.put(apk.getAbsolutePath(),info.packageName);
                    keys.put(apk,key);revisions.put(apk,rev);
                }
            }catch(PackageManager.NameNotFoundException|SecurityException ex){skipped++;}
        }
        SharedPreferences.Editor cleanup=prefs.edit();
        for(String key:prefs.getAll().keySet()){
            String canonical=key.startsWith("seen.")?key.substring(5):key;
            if(canonical.startsWith("apk.")&&!liveKeys.contains(canonical))cleanup.remove(key);
        }
        cleanup.apply();
        String profile=mode==ScanMode.LARGE?"Large app review":extended?"Extended app scan":background?"Charging app scan":"Standard app scan";
        if(files.isEmpty())return new Verdict(0,skipped+(unchanged==0&&skipped==0?1:0),0,profile+"\n"+unchanged+" recently checked  ·  "+skipped+" unavailable or too large\n"+
                (unchanged==0&&skipped==0?"No eligible apps were visible.":"No new files to check."),unchanged,unchanged+skipped);
        // Persist progress independently of the last finished result. A new process
        // can still report an interruption without marking remaining files clean.
        need(prefs.edit().putInt("apps-progress",unchanged)
                .putInt("apps-planned",unchanged+files.size()+skipped).commit(),"Cannot save app progress.");
        progress.accept("Preparing the local scanner for "+files.size()+" APK files");
        // Oldest first on battery-managed jobs so signature refreshes cannot starve the large files.
        if(background){
            files.sort(Comparator.comparingLong((File f)->Math.max(previous.get(f),prefs.getLong("seen."+keys.get(f),0L)))
                .thenComparingLong(File::length));
        }else files.sort(Comparator.comparingLong(File::length));
        int matches=0,partial=0,done=0,large=0,extraFiles=0;
        int timed=0,encrypted=0,contentLimit=0,readError=0;
        String paused="";
        long parts=0,tried=0;
        StringBuilder detail=new StringBuilder();
        long started=android.os.SystemClock.elapsedRealtime();
        int complete=0;
        try(ScanMode.Watch watch=new ScanMode.Watch(this,mode,started);
            Session session=new Session(this,mode)){
            for(File apk:files){
                check();
                long elapsed=android.os.SystemClock.elapsedRealtime()-started;
                if(background&&elapsed>395000)break;
                if(extended){
                    paused=elapsed>=LONG_RUN_LIMIT?"Three-hour window reached.":readiness(false,mode);
                    if(!paused.isEmpty())break;
                }
                progress.accept("Checking app files · "+(done+1)+" of "+files.size());
                String result;
                boolean over=apk.length()>mode.fileBytes;
                if(over)large++;
                try{result=over?"incomplete":session.scan(apk);}
                catch(IOException problem){check();if(process==null||!process.isAlive())throw problem;result="incomplete";}
                check();
                if(result.equals("ok")){
                    try{
                        long changed=pm.getPackageInfo(labels.get(apk.getAbsolutePath()),0).lastUpdateTime;
                        String nowRev=prefix+changed+"/"+apk.length()+"/"+apk.lastModified()+"/";
                        if(!apk.isFile()||!nowRev.equals(revisions.get(apk)))result="incomplete";
                    }catch(PackageManager.NameNotFoundException|SecurityException ex){result="incomplete";}
                }
                if(result.equals("incomplete")){
                    partial++;
                    if(!over&&!session.lastLimit.isEmpty())progress.accept("Full check reached "+session.lastLimit);
                    if(!over){
                        switch(session.lastGap){
                            case "time": timed++;break;
                            case "contents": contentLimit++;break;
                            case "encrypted": encrypted++;break;
                            default: readError++;break;
                        }
                    }
                    long nowMs=android.os.SystemClock.elapsedRealtime();
                    long deadline=background?Math.min(nowMs+60000,started+480000):nowMs+120000;
                    if(nowMs<deadline){
                        progress.accept("Inspecting app components · "+(done+1)+" of "+files.size());
                        Components part=new Components();
                        part.inspect(apk,session,this,deadline);
                        check();
                        if(process==null||!process.isAlive())throw new IOException("Scanner stopped. Completed checks were saved.");
                        if(part.checked>0)extraFiles++;
                        parts+=part.checked;tried+=part.attempted;
                        if(!part.match.isEmpty())result=part.match;
                    }
                }
                if(background)prefs.edit().putLong("seen."+keys.get(apk),System.currentTimeMillis()).apply();
                if(result.equals("ok")){
                    complete++;
                    need(prefs.edit().putString(keys.get(apk),revisions.get(apk)+System.currentTimeMillis())
                            .putInt("apps-progress",complete+unchanged).commit(),"Could not save this app check.");
                    progress.accept("Full check completed · "+(done+1)+" of "+files.size());
                }else if(!result.equals("incomplete")){
                    matches++;
                    if(detail.length()<1700)detail.append("\n").append(labels.get(apk.getAbsolutePath())).append("  ·  ").append(result);
                    Refresh.record(app,new Verdict(matches,partial,done+1,"Potential threat detected"+detail+"\nCheck the app and its source in Android settings. Nothing was removed."));
                }
                done++;
            }
        }catch(IOException|InterruptedException stopped){
            // A watchdog pause can kill clamd mid-response. The unfinished
            // archive and all remaining files stay outside the completed set.
            if(!cancelled||pauseReason.isEmpty()||Thread.currentThread().isInterrupted())throw stopped;
            paused=pauseReason;
        }
        if(!cancelled||pauseReason.isEmpty())check();
        else paused=pauseReason;
        int remaining=files.size()-done;
        int errors=partial+skipped+remaining;
        String head=matches>0?"Potential threat detected":errors>0?"Partial scan":"No known threats detected";
        String text=profile+"\n"+head+"\n"+amount(done,"APK file attempted","APK files attempted")+"  ·  "+amount(matches,"match","matches")+detail;
        text+="\n"+(complete+unchanged)+" of "+(unchanged+files.size()+skipped)+" app file checks complete, including recent results.";
        if(tried>0)text+="\n"+parts+" of "+tried+" selected components checked across "+amount(extraFiles,"partial package","partial packages")+".";
        if(large>0)text+="\n"+amount(large,"package","packages")+" exceeded the full scan size.";
        if(timed>0)text+="\n"+timed+" reached the full scan time limit.";
        if(contentLimit>0)text+="\n"+contentLimit+" reached a content limit.";
        if(encrypted>0)text+="\n"+encrypted+" contained encrypted data.";
        if(readError>0)text+="\n"+readError+" could not be fully read or scanned.";
        if(partial>0)text+="\n"+amount(partial,"file","files")+" incomplete after the full scan.";
        if(!paused.isEmpty())text+="\n"+paused;
        if(skipped>0)text+="\n"+amount(skipped,"file","files")+" too large or unavailable.";
        if(unchanged>0)text+="\n"+amount(unchanged,"file","files")+" recently checked and unchanged.";
        if(remaining>0)text+="\n"+amount(remaining,"file remains","files remain")+" for the next scan.";
        if(matches>0)text+="\nCheck the app and its source in Android settings. Nothing was removed.";
        return new Verdict(matches,errors,done,text,complete+unchanged,unchanged+files.size()+skipped);
    }
}
