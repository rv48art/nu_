// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import art.nu.policy.Vpn;
import android.app.*;
import android.app.job.*;
import android.content.*;
import android.graphics.*;
import android.os.*;
import java.util.*;
import java.util.concurrent.atomic.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.function.*;

public final class Checks extends Instrumentation {
    Guard h;
    final art.nu.qa.TestScreen display=new art.nu.qa.TestScreen();
    boolean privateUi;
    Engine engine;
    String suite;
    int count=0;
    @Override public void onCreate(Bundle b){
        super.onCreate(b);suite=b==null?"native":b.getString("suite","native");start();
    }
    void say(String s){Bundle b=new Bundle();b.putString("stream",s+"\n");sendStatus(1,b);}
    void need(boolean yes,String name){if(!yes)throw new AssertionError(name);count++;}
    void ui(Runnable r){
        AtomicReference<Throwable> fail=new AtomicReference<>();
        runOnMainSync(()->{try{r.run();}catch(Throwable e){fail.set(e);}});
        if(fail.get()!=null)throw new AssertionError("UI",fail.get());
    }
    boolean is(BooleanSupplier ok){AtomicBoolean b=new AtomicBoolean();ui(()->b.set(ok.getAsBoolean()));return b.get();}
    void shot(String name)throws Exception{
        waitForIdleSync();SystemClock.sleep(350);
        AtomicReference<Bitmap> capture=new AtomicReference<>();
        ui(()->{
            if(privateUi)display.layout(h.root);
            Bitmap bitmap=Bitmap.createBitmap(h.root.getWidth(),h.root.getHeight(),Bitmap.Config.ARGB_8888);
            h.root.draw(new Canvas(bitmap));capture.set(bitmap);
        });
        File dir=h.getExternalFilesDir("proof");need(dir!=null,"Missing directory");
        try(OutputStream file=new FileOutputStream(new File(dir,name+".png"))){
            need(capture.get().compress(Bitmap.CompressFormat.PNG,100,file),"PNG");
        }finally{capture.get().recycle();}
        say("Captured "+name);
    }
    void basic()throws Exception{
        engine.setup();
        say("Version  "+engine.version());
        say(engine.verifySeeds());
        long start=SystemClock.elapsedRealtime();
        // Harmless standard EICAR test, sent to the scanner's stdin only.
        String vector=String.join("","X5O!P%@AP[4\\","PZX54(P^)7CC)7}","$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*");
        byte[] sample=vector.getBytes(StandardCharsets.US_ASCII);
        need(sample.length==68&&Engine.hex(MessageDigest.getInstance("SHA-256").digest(sample)).equals("275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f"),"Test fixture");
        Engine.Run detect=engine.inspect(Collections.emptyList(),sample,185);
        say("EICAR status "+detect.code+" after "+(SystemClock.elapsedRealtime()-start)+" ms");
        need(detect.code==1&&detect.log.toLowerCase(Locale.ROOT).contains("eicar")&&detect.log.contains(" FOUND"),"Standard EICAR must alert");
        Engine.Verdict result=Engine.result(detect,1,Collections.emptyMap());
        need(result.matches==1&&result.unreadable==0,"Alert count");say(result.text);
        start=SystemClock.elapsedRealtime();
        Engine.Run normal=engine.inspect(Collections.emptyList(),"nu_ Guard local scan. Hello world.\n".getBytes(StandardCharsets.UTF_8),185);
        say("Control status "+normal.code+" after "+(SystemClock.elapsedRealtime()-start)+" ms");
        Engine.Verdict safe=Engine.result(normal,1,Collections.emptyMap());
        need(normal.code==0&&safe.matches==0&&safe.unreadable==0,"Clean control");
        say(safe.text);
        Engine.Verdict limited=Engine.result(new Engine.Run(1,"sample: Heuristics.Limits.Exceeded.MaxFileSize FOUND\nScanned files: 1\nInfected files: 1\n"),1,Collections.emptyMap());
        need(limited.matches==0&&limited.unreadable==1,"Scan limit status");
        long now=System.currentTimeMillis();
        need(Guard.freshness(now,now,now,now,false).equals("Definitions current"),"Current");
        need(Guard.freshness(now,now,0,now,false).equals("Offline definitions"),"Offline");
        need(Guard.freshness(now,now-73*Refresh.HOUR,now,now,false).equals("Definitions are stale"),"Stale");
        need(Guard.freshness(now,now,now-1000,now,false).equals("Check updates"),"Failed attempt");
        need(Guard.freshness(now,now,now,now,true).equals("Engine update needed"),"Outdated");
        need(Guard.freshness(now,now+360000,now,now,false).equals("Check device time"),"Future");
        need(Session.verdict("p: OK").equals("ok"),"Response check");
        need(Session.verdict("p: Heuristics.Encrypted.Zip FOUND").equals("incomplete"),"Encrypted");
        need(Session.verdict("p: scan read failed ERROR").equals("incomplete"),"Unavailable");
        need(Session.verdict("p: Heuristics.Limits.Exceeded.MaxFiles FOUND").equals("incomplete"),"Recursion limit");
        need(!Guard.freshness(now,now,now-25*Refresh.HOUR,0,false).equals("Definitions current"),"Confirmation age");
        need(Engine.amount(1,"file","files").equals("1 file")&&Engine.amount(0,"file","files").equals("0 files"),"Unit labels");
        need(engine.stamp().version>=Engine.SEED,"Current seed");
        need(engine.scanPower(2,2,53,100,290)==1,"USB charging");
        need(engine.scanPower(1,5,100,100,299)==1,"Full on power");
        need(engine.scanPower(4,2,1,4,399)==1,"25% minimum on wireless power");
        need(engine.scanPower(0,2,90,100,290)==0,"Disconnect pauses");
        need(engine.scanPower(2,3,95,100,290)==0,"USB discharging pauses");
        need(engine.scanPower(1,4,95,100,290)==0,"Connected but not charging");
        need(engine.scanPower(1,1,95,100,290)==0,"Unknown status pauses");
        need(engine.scanPower(2,2,24,100,290)==2,"Reserve low");
        need(engine.scanPower(2,2,34,0,290)==2,"Unknown capacity");
        need(engine.scanPower(2,2,101,100,290)==2,"Invalid capacity");
        need(engine.scanPower(2,2,53,100,400)==3,"Hot battery");
        say("PASS  nu_ ScanPower · connection, status, reserve and temperature");
        long room=3000*Components.M;
        need(Engine.readiness(true,false,true,room).isEmpty(),"Ready");
        need(!Engine.readiness(false,false,true,room).isEmpty(),"Power");
        need(!Engine.readiness(true,true,true,room).isEmpty(),"Thermal");
        need(!Engine.readiness(true,false,false,room).isEmpty(),"Memory");
        need(!Engine.readiness(true,false,true,Components.M).isEmpty(),"Space");
        need(Session.gap("p: OK",240000,240000).equals("time"),"Delayed result");
        need(Session.gap("p: Heuristics.Limits.Exceeded.MaxFiles FOUND",0,110000).equals("contents"),"Content gap");
        need(Session.gap("p: Heuristics.Encrypted.Zip FOUND",0,110000).equals("encrypted"),"Encrypted gap");
        need(Session.gap("p: read ERROR",0,110000).equals("read"),"Read gap");
        boolean blocked=false;
        try{engine.apps(true,ScanMode.EXTENDED,s->{});}catch(IOException expected){blocked=expected.getMessage().contains("manual only");}
        need(blocked,"No unattended extended scans");
        blocked=false;
        try{engine.apps(true,ScanMode.LARGE,s->{});}catch(IOException expected){blocked=expected.getMessage().contains("manual only");}
        need(blocked,"No unattended large app review");
        ScanMode.STANDARD.allow(true);
        ScanMode.EXTENDED.allow(false);
        ScanMode.LARGE.allow(false);
        need("MaxScanSize".equals(Session.limit("check: Heuristics.Limits.Exceeded.MaxScanSize FOUND")),"Known limit");
        need(Session.limit("check: OK").isEmpty()&&Session.limit("check: TestRule FOUND").isEmpty(),"Do not confuse matches with limits");
        need(ScanMode.STANDARD.fileBytes==Engine.FILE_LIMIT&&ScanMode.STANDARD.timeoutMs==110000,"No daily expansion");
        need(ScanMode.EXTENDED.fileBytes==512*Components.M&&ScanMode.EXTENDED.timeoutMs==240000,"Extended budget");
        need(ScanMode.LARGE.fileBytes==1024*Components.M&&ScanMode.LARGE.timeoutMs==1800000,"Large budget");
        need(ScanMode.LARGE.expandedMiB==3072&&ScanMode.LARGE.entryLimit==30000,"Expansion bound");
        long ram=3072*Components.M,disk=6144*Components.M;
        need(ScanMode.largeResources(true,ram,disk,399).isEmpty(),"Resource boundary");
        need(!ScanMode.largeResources(true,ram-1,disk,250).isEmpty(),"Reserve on start");
        need(!ScanMode.largeResources(false,1536*Components.M-1,disk,250).isEmpty(),"Reserve during review");
        need(!ScanMode.largeResources(false,ram,disk-1,250).isEmpty(),"Storage boundary");
        need(!ScanMode.largeResources(false,ram,disk,400).isEmpty(),"Warm battery");
        need(ScanMode.largeResources(false,1536*Components.M,disk,-1).isEmpty(),"Missing optional temperature sensor");
        String base=Engine.revision(63,Engine.SEED,339);
        need(base.equals(Engine.VERSION+"/"+Engine.SEED+"/"),"Seed cache compatibility");
        need(!base.equals(Engine.revision(64,Engine.SEED,339)),"Main invalidation");
        need(!base.equals(Engine.revision(63,Engine.SEED+1,339)),"Daily invalidation");
        need(!base.equals(Engine.revision(63,Engine.SEED,340)),"Bytecode invalidation");
        need(engine.databaseRevision(engine.stamp().version).equals(engine.prefs.getString("revision","")),"Saved database identity");
        need(Session.gap("p: OK",1800000,1800000).equals("time"),"Delayed large result");
        say("PASS  Large review limits, power, storage and all three definition cache revisions");
        say("PASS  Power, heat, memory, space, scan limits and manual-only policy");
        say("PASS  Detection, control, incomplete results, and update states");
    }
    void daemon()throws Exception{
        engine.setup();
        String vector=String.join("","X5O!P%@AP[4\\","PZX54(P^)7CC)7}","$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*");
        long start=SystemClock.elapsedRealtime();
        try(Session session=new Session(engine)){
            say("Private session ready after "+(SystemClock.elapsedRealtime()-start)+" ms");
            String alert=session.test(vector.getBytes(StandardCharsets.US_ASCII));
            need(alert.toLowerCase(Locale.ROOT).contains("eicar"),"EICAR alert");
            need(session.test("nu_ clean control".getBytes(StandardCharsets.UTF_8)).equals("ok"),"Clean control");
            need(session.scan(new File(getTargetContext().getApplicationInfo().publicSourceDir)).equals("ok"),"Signed Guard APK");
            byte[] control=vector.getBytes(StandardCharsets.US_ASCII);
            java.util.zip.CRC32 crc=new java.util.zip.CRC32();crc.update(control);
            long deadline=SystemClock.elapsedRealtime()+120000;
            String answer=session.component(new ByteArrayInputStream(control),control.length,crc.getValue(),deadline);
            need(answer.toLowerCase(Locale.ROOT).contains("eicar"),"Member stream test");
            need(session.component(new ByteArrayInputStream(control),control.length,1,deadline).equals("incomplete"),"Member CRC");
            need(session.component(new ByteArrayInputStream(control),control.length+1,crc.getValue(),deadline).equals("incomplete"),"Short member");
            need(session.component(new ByteArrayInputStream(control),control.length,crc.getValue(),0).equals("incomplete"),"Member deadline");
            need(session.component(new ByteArrayInputStream(control),Components.PER_MEMBER+1,crc.getValue(),deadline).equals("incomplete"),"Member size");
            need(Components.priority("classes.dex")==0&&Components.priority("classes2.dex")==1&&
                    Components.priority("AndroidManifest.xml")==2&&Components.priority("lib/x86_64/libnu.so")==3&&
                    Components.priority("assets/auku.gguf")==-1,"Selection");
            java.util.zip.ZipEntry impossible=new java.util.zip.ZipEntry("classes.dex");
            impossible.setSize(300001);impossible.setCompressedSize(20);
            need(!Components.eligible(impossible),"Ratio");
            File sample=File.createTempFile("guard-", ".fixture",engine.temp);
            try{
                try(java.util.zip.ZipOutputStream out=new java.util.zip.ZipOutputStream(new FileOutputStream(sample))){
                    out.putNextEntry(new java.util.zip.ZipEntry("assets/note.txt"));out.write(44);out.closeEntry();
                    out.putNextEntry(new java.util.zip.ZipEntry("classes.dex"));out.write(control);out.closeEntry();
                }
                Components second=new Components();
                second.inspect(sample,session,engine,deadline);
                need(second.attempted==1&&second.checked==1&&second.match.toLowerCase(Locale.ROOT).contains("eicar"),"Selected entry from archive");
            }finally{sample.delete();}
            say("PASS  Bounded APK streams, component selection, test detection and incomplete results");
            say("PASS  On-device scan service, EICAR, clean sample and own APK");
        }
        need(engine.process==null&&!new File(engine.base,"local.sock").exists(),"Stopped");
    }
    void surface()throws Exception{
        Intent intent=new Intent(Intent.ACTION_MAIN).setClassName("art.nu.guard","art.nu.guard.Guard")
            .addCategory(Intent.CATEGORY_LAUNCHER).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TASK);
        if(privateUi){intent.setFlags(0);h=(Guard)display.open(this,intent);}
        else {
            if(!Build.HARDWARE.startsWith("ranchu")&&!Build.HARDWARE.startsWith("goldfish"))throw new AssertionError("Visible QA is emulator-only");
            h=(Guard)startActivitySync(intent);
        }waitForIdleSync();
        long deadline=SystemClock.elapsedRealtime()+427000;
        while(SystemClock.elapsedRealtime()<deadline&&!is(()->h.active==null))SystemClock.sleep(200);
        need(is(()->h.active==null),"Startup");
        say("UI result  "+h.info);
        need(h.planned(Refresh.FEED),"Update check not scheduled");
        android.app.job.JobScheduler j=h.getSystemService(android.app.job.JobScheduler.class);
        android.app.job.JobInfo job=j.getPendingJob(Refresh.FEED);
        need(job.isPeriodic()&&job.isPersisted()&&job.getIntervalMillis()==6*Refresh.HOUR,"Definition job");
        job=j.getPendingJob(Refresh.ENGINE);
        need(job!=null&&job.isPeriodic()&&job.isPersisted()&&job.isRequireBatteryNotLow()&&job.getIntervalMillis()==24*Refresh.HOUR,"Engine job");
        say("PASS  Persistent 6 h definition and 24 h engine jobs");
        if(h.status.getBoolean("scheduled",true)){
            job=j.getPendingJob(Refresh.APPS);
            need(job!=null&&job.isPeriodic()&&job.isPersisted()&&job.isRequireCharging()&&job.getIntervalMillis()==24*Refresh.HOUR,"Charging job");
            say("PASS  Daily charging scan job registered");
        }
        say("Scheduled update verified. Google settings available "+h.playAvailable());
        need(!h.status.getBoolean("pending",false)&&!h.status.getBoolean("findings",false),"Review local findings privately");
        Guard.Coverage c=Guard.Coverage.read(h.status);
        if(c.hasCount()){
            need(c.complete>=0&&c.total>=c.complete,"Package counts");
            say("Coverage  "+c.complete+" / "+c.total);
        }
        shot("Guard");ui(h::vpn);shot("VPN");ui(h::updates);shot("Updates");ui(h::coverage);shot("Coverage");
        ui(h::largeReview);need(is(()->"large".equals(h.page)&&h.active==null),"Large review needs an explicit start");shot("LargeReview");ui(h::settings);shot("GuardSettings");ui(h::device);shot("DeviceSecurity");
        ui(h::appearance);shot("GuardAppearance");ui(h::about);shot("Scope");
    }
    @Override public void onStart(){
        boolean pass=false;Bundle results=new Bundle();
        engine=new Engine(getTargetContext());
        try{
            say("nu_ Guard 0.3.12  ·  "+Build.MODEL+"  ·  Android "+Build.VERSION.RELEASE+" / "+Build.VERSION.SDK_INT+"  ·  "+Build.SUPPORTED_ABIS[0]);
            if(suite.equals("vpn")||suite.equals("security")||suite.equals("health")){
                Context c=getTargetContext();
                for(int m=0;m<16;m++){
                    boolean seen=(m&8)!=0,online=(m&4)!=0,vpn=(m&2)!=0,valid=(m&1)!=0;
                    need(Vpn.classify(c,seen,online,vpn,valid)==(!seen?0:!online?1:!vpn?2:valid?4:3),"VPN policy "+m);
                }
                say("PASS  16 VPN policy combinations");
                Intent settings=Vpn.settings(c),client=Vpn.client(c);
                say("Default network  "+Vpn.title(Vpn.read(c))+" · Android settings "+(settings!=null)+" · signed WireGuard "+(client!=null));
                if(suite.equals("vpn")){
                    need(settings!=null,"Settings unavailable");
                    need(client!=null&&client.getComponent().getPackageName().equals(Vpn.CLIENT),"WireGuard unavailable");
                }
                need(Engine.feedFailure("Invalid certs directory /private/").contains("Signing"),"Trust failure");
                need(Engine.feedFailure("ERROR: Database test FAILED.").contains("verification"),"Update test");
                need(!Engine.feedFailure("https://example.invalid/?private").contains("private"),"Safe diagnostics");
                need(Engine.feedFailure("HTTP 429").contains("Wait"),"Rate limit");
                engine.setup();
                ProcessBuilder fresh=engine.executable("freshclam",Collections.emptyList());
                need(engine.certs.getAbsolutePath().equals(fresh.environment().get("CVD_CERTS_DIR")),"LibClamAV certificate path");
                need(fresh.command().contains("--cvdcertsdir="+engine.certs),"Tool certificate path");
                List<String> config=java.nio.file.Files.readAllLines(new File(engine.base,"freshclam.conf").toPath());
                need(config.contains("CVDCertsDirectory "+engine.certs)&&config.contains("TestDatabases yes"),"FreshClam path and testing");
                SharedPreferences p=engine.prefs;
                long now=System.currentTimeMillis();
                String state=Guard.freshness(now,p.getLong("published",0),p.getLong("confirmed",0),p.getLong("attempt",0),p.getBoolean("outdated",false));
                boolean ok=Patches.current(p,now);
                say("Engine "+engine.active+" verified "+ok+" · Daily "+p.getInt("daily",0)+" · "+state);
                say("Updates enabled · definitions "+p.getBoolean("auto",true)+" · engine "+p.getBoolean("engine-auto",true)+" · scheduled scans "+p.getBoolean("scheduled",true));
                say("App coverage "+p.getInt("apps-complete",0)+" / "+p.getInt("apps-total",0)+" · partial "+p.getBoolean("apps-partial",false)+" · previous database "+Engine.coverageExpired(p)+" · pending finding "+p.getBoolean("pending",false));
                if(suite.equals("health")){
                    need(ok&&state.equals("Definitions current")&&!p.contains("feed-failure"),"Current confirmation");
                    need(!Engine.coverageExpired(p)&&p.getInt("apps-total",0)>0&&!p.getBoolean("apps-partial",true)&&!p.contains("apps-start"),"Complete current app check");
                    need(Status.state(c,p,true,now)==0,"Protection state requires attention");
                }
            }
            else if(suite.equals("release")||suite.equals("bulletin")){
                Context app=getTargetContext();
                for(int mask=0;mask<16;mask++){
                    boolean a=(mask&1)!=0,b=(mask&2)!=0,c=(mask&4)!=0,d=(mask&8)!=0;
                    int result=art.nu.policy.Rules.evaluate(app,"Release","known",a,"behind",b,"live",c,"same",d);
                    need(result==(!a?0:b?1:!c?4:d?2:3),"Reference decision "+mask);
                }
                String stub="<tr><td><a href=\"/docs/security/bulletin/2026/2026-11-01\">November</a></td><td>2026-11-01<br>\n 2026-11-05</td></tr>";
                String dec=stub.replace("-11-","-12-");
                String table=stub+dec+stub.replace("-11-","-10-");
                java.time.LocalDate now=java.time.LocalDate.of(2026,12,28);
                for(int mask=0;mask<16;mask++){
                    boolean file=(mask&1)!=0,delta=(mask&2)!=0,large=(mask&4)!=0,medium=(mask&8)!=0;
                    int p=art.nu.policy.Rules.evaluate(app,"Database","exclusive",file!=delta,"cld",delta,"large",large,"medium",medium);
                    need(p==((file==delta)?0:delta?4:large?3:medium?2:1),"Database decision "+mask);
                }
                long unit=1024L*1024L;
                long[] samples={1,4*unit,4*unit+1,48*unit,48*unit+1,100*unit};
                for(int i=0;i<samples.length;i++){
                    int action=Engine.verificationPolicy(app,true,false,samples[i]);
                    need(Engine.verificationSeconds(action)==(i<2?90:i<4?150:240),"Bounded verification time");
                }
                for(int code:new int[]{0,4,5,-1}){
                    boolean invalid=false;
                    try{Engine.verificationSeconds(code);}catch(IOException ok){invalid=true;}
                    need(invalid,"Rejected ambiguous file choice");
                }
                String label="<a href=\"/docs/security/bulletin/2026/2026-12-01\">English</a>";
                String page="<nav>"+label+label+"</nav><table><tr><th>Month</th></tr>"+
                    table.replace("2026-12-01<br>",label+"</td><td>2026-12-01<br>")+"</table>";
                need("2026-12-05".equals(ReleaseStatus.bulletin(page,now)),"Ignore navigation and repeated translations");
                for(String changed:new String[]{page.replace("12-01\">English","11-01\">English"),page+dec,page.replace("2026-12-","2026-13-")}){
                    boolean bad=false;
                    try{ReleaseStatus.bulletin(changed,now);}catch(IOException expected){bad=true;}
                    need(bad,"Ambiguous or impossible dates");
                }
                need("2026-12-05".equals(ReleaseStatus.bulletin(table,now)),"Unsorted dates");
                for(String bad:new String[]{"",stub,stub+stub,table.replace("-12-05","-12-06"),
                     table.replace("-12-01<br>","-11-01<br>"),table+dec.replace("2026","2028")}){
                    try{ReleaseStatus.bulletin(bad,now);need(false,"Accept invalid bulletin");}catch(IOException ok){need(true,"Rejected bulletin");}
                }
                String valid="{\"alpha_version\":\"164.0a1\", \"version\":\"162.0.2\"}";
                need("162.0.2".equals(ReleaseStatus.mozilla(valid)),"Stable channel");
                for(String bad:new String[]{"{}","<html>",valid+"!",valid.replace("162.0.2","100.0.8"),
                     valid.replace("alpha_version","version"),valid.replace("162.0.2","163.0b1")}){
                    boolean failed=false;
                    try{ReleaseStatus.mozilla(bad);}catch(Exception ok){failed=true;}
                    need(failed,"Rejected other channel");
                }
                need(ReleaseStatus.compare("162.0.10","162.0.2")>0,"Numeric versions");
                need(ReleaseStatus.compare("162.1","162.1.0")==0,"Trailing zero");
                need(ReleaseStatus.evaluate(app,true,"2026-11-05","2026-12-05",false)==1,"Newer bulletin known offline");
                need(ReleaseStatus.evaluate(app,true,"2026-11-05","2026-12-05",true)==1,"Verified newer bulletin");
                need(ReleaseStatus.evaluate(app,true,"2026-12-05","2026-12-05",false)==4,"Saved reference");
                need(ReleaseStatus.evaluate(app,true,"2026-12-05","2026-12-05",true)==2,"Same date");
                need(ReleaseStatus.evaluate(app,true,"2026-02-30","2026-12-05",true)==0,"Invalid date");
                need(ReleaseStatus.evaluate(app,false,"164.0a1","162.0.2",true)==0,"Not a stable number");
                need(ReleaseStatus.evaluate(app,false,"162.1","162.0.2",true)==3,"Higher version");
                need(ReleaseStatus.evaluate(app,false,null,"162.0.2",false)==0,"Absent browser");
                try{ReleaseStatus.read(new ByteArrayInputStream(new byte[8]),7);need(false,"Over limit");}catch(IOException good){need(true,"Over limit");}
                try{ReleaseStatus.read(new ByteArrayInputStream(new byte[]{(byte)0x80}),1);need(false,"Invalid encoding");}catch(IOException good){need(true,"Invalid encoding");}
                String patch=ReleaseStatus.devicePatch(),browser=ReleaseStatus.installedFirefox(app);
                say("Installed patch "+patch+" · Firefox "+browser);
                need("2026-11-05".equals(patch)&&"162.0.2".equals(browser),"Expected Android 17 emulator");
                if(suite.equals("bulletin")){
                    ReleaseStatus data=ReleaseStatus.load();
                    say("Android bulletin "+data.patch+" · Firefox "+data.browser);
                    need(data.patch!=null&&data.browser!=null,"Public reference comparison");
                    need(ReleaseStatus.evaluate(app,true,patch,data.patch,true)==1,"Android needs review");
                    need(ReleaseStatus.evaluate(app,false,browser,data.browser,true)==2||ReleaseStatus.evaluate(app,false,browser,data.browser,true)==1,"Latest stable or newer available");
                }
            }
            else if(suite.equals("integrity")){
                for(int mask=0;mask<16;mask++){
                    boolean a=(mask&1)!=0,b=(mask&2)!=0,c=(mask&4)!=0,d=(mask&8)!=0;
                    need(ProductIntegrity.evaluate(engine,a,b,c,d)==(!a?0:!b?2:!c?0:d?1:2),"Bad integrity rule");
                }
                for(String dir:new String[]{"Nu_art_haru_nu_pipi","Nu_art_nu_home"}){
                    for(boolean full:new boolean[]{false,true}){
                        for(int part=0;part<=32;part++){
                            String expected=part==0?dir+".apk":(full?dir+"-":"")+"config.harures"+part+".apk";
                            need(expected.equals(ProductIntegrity.factoryName(engine,dir,part,full)),"Factory filename "+part);
                        }
                    }
                }
                for(String dir:new String[]{"../Game","Nu_x/y","Nu_","Nu_a.b","Nu_x\\y","Nu_x:z"}){
                    try{ProductIntegrity.factoryName(engine,dir,1,true);need(false,"Unexpected game folder");}
                    catch(java.io.IOException good){need(true,"Rejected unsafe folder");}
                }
                for(int part:new int[]{-1,33}){
                    try{ProductIntegrity.factoryName(engine,"Nu_art",part,true);need(false,"Unexpected split");}
                    catch(java.io.IOException good){need(true,"Rejected split number");}
                }
                ProductIntegrity.Result r=ProductIntegrity.check(engine,this::say);
                say(r.summary());say("Bytes read "+r.bytes);
                need(r.ok>=6&&r.changed==0&&r.missing==0,"Original package verification");
            }else if(suite.equals("preloads")){
                for(int mask=0;mask<16;mask++){
                    boolean self=(mask&1)!=0,system=(mask&2)!=0,included=(mask&4)!=0,updated=(mask&8)!=0;
                    boolean result=art.nu.policy.Rules.evaluate(getTargetContext(),"PackageScope","self_app",self,
                         "system",system,"included",included,"updated",updated)==1;
                    need(result==(!self&&(!system||included||updated)),"Package policy "+mask);
                }
                android.content.pm.PackageManager pm=getTargetContext().getPackageManager();
                java.io.File product=new java.io.File("/product/etc/nu-product.json");
                org.json.JSONArray apps=new org.json.JSONObject(new String(java.nio.file.Files.readAllBytes(product.toPath()),java.nio.charset.StandardCharsets.UTF_8)).getJSONArray("packages");
                java.util.Set<String> expected=new java.util.TreeSet<>();
                for(int index=0;index<apps.length();index++)expected.add(apps.getJSONObject(index).getString("id"));
                java.util.Set<String> ids=new java.util.TreeSet<>(),upgrades=new java.util.TreeSet<>();
                int counted=0;
                for(android.content.pm.ResolveInfo row:pm.queryIntentActivities(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER),0)){
                    android.content.pm.ApplicationInfo ai=row.activityInfo.applicationInfo;
                    boolean preloaded=ai.publicSourceDir!=null && ai.publicSourceDir.startsWith("/product/app/Nu_");
                    boolean upgraded=(ai.flags&android.content.pm.ApplicationInfo.FLAG_UPDATED_SYSTEM_APP)!=0;
                    if(!preloaded&&!(upgraded&&expected.contains(ai.packageName)))continue;
                    if(!ids.add(ai.packageName))continue;
                    if(upgraded)upgrades.add(ai.packageName);
                    boolean self=ai.packageName.equals(getTargetContext().getPackageName());
                    boolean selected=art.nu.policy.Rules.evaluate(getTargetContext(),"PackageScope","self_app",self,
                         "system",(ai.flags&android.content.pm.ApplicationInfo.FLAG_SYSTEM)!=0,"included",preloaded,"updated",upgraded)==1;
                    need(selected!=self,"Incorrect scan selection "+ai.packageName);
                    if(selected){
                        java.util.List<String> paths=new java.util.ArrayList<>();paths.add(ai.publicSourceDir);
                        if(ai.splitPublicSourceDirs!=null)java.util.Collections.addAll(paths,ai.splitPublicSourceDirs);
                        for(String path:paths){
                            try(java.io.InputStream input=new java.io.FileInputStream(path)){
                                need(input.read()==80 && input.read()==75,"Unreadable APK "+ai.packageName);
                                counted++;
                            }
                        }
                    }
                }
                say("Installed updates "+upgrades.size()+" readable APKs "+counted);
                need(ids.size()>=18 && ids.equals(expected),"Visible product packages "+ids+" vs "+expected);
                need(getTargetContext().checkSelfPermission("android.permission.ACCESS_LOCAL_NETWORK")!=android.content.pm.PackageManager.PERMISSION_GRANTED,"No implicit local network grant");
                say("PASS 16 policy cases. Visible product packages "+ids.size()+" "+String.join(" ",ids));
            }
            else if(suite.equals("triage"))Triage.report(engine,this);
            else if(suite.equals("native"))basic();
            else if(suite.equals("daemon"))daemon();
            else if(suite.equals("patch")||suite.equals("cold")||suite.equals("policies")){
                Refresh.schedule(engine.app);
                JobScheduler j=engine.app.getSystemService(JobScheduler.class);
                JobInfo job=j.getPendingJob(Refresh.ENGINE);
                need(job!=null&&job.isPeriodic()&&job.isPersisted()&&job.getIntervalMillis()==24*Refresh.HOUR,"Daily engine job");
                need(j.getPendingJob(Refresh.FEED)!=null&&j.getPendingJob(Refresh.FEED).getIntervalMillis()==6*Refresh.HOUR,"Six hour definitions");
                if(suite.equals("policies")){
                    for(int i=0;i<32;i++){
                        boolean a=(i&1)!=0,f=(i&2)!=0,e=(i&4)!=0,u=(i&8)!=0,p=(i&16)!=0;
                        int k=art.nu.policy.Rules.evaluate(engine.app,"Protection","alert",a,"feed_ok",f,"engine_ok",e,"automatic",u,"partial",p);
                        need(k==(a?3:(!f||!e)?1:!u?2:p?4:0),"Protection rule "+i);
                    }
                    need(art.nu.policy.Rules.evaluate(engine.app,"NextCheck","feed_enabled",true,"feed_age",0,"feed_interval",21600,"engine_enabled",true,"engine_age",86400,"engine_interval",86400)==2,"Due engine");
                    need(art.nu.policy.Rules.evaluate(engine.app,"Engine","authentic",true,"compatible",true,"active",500002,"offered",500001,"bootstrap",true)==2,"Refuse rollback");
                    say("PASS  nu_ decisions for alerts, coverage, updates and rollback");
                }else{
                    engine.setup();
                    say("Starting engine "+engine.active+" source "+(engine.module==null?"bundled":"signed online libraries"));
                    if(suite.equals("patch"))say(new Patches(engine).update());
                    need(engine.module!=null,"Missing verified engine");
                    need(!engine.prefs.getBoolean("engine-repair",false),"Unexpected recovery");
                    need(Patches.current(engine.prefs,System.currentTimeMillis()),"Fresh confirmation");
                    need(engine.active.equals(engine.prefs.getString("engine-high-version","")),"Engine stamp");
                    say("PASS  Active engine "+engine.version()+" / Termux "+engine.active);
                    say("PASS  Signed libraries active  "+engine.module.list().length);
                }
            }
            else if(suite.equals("update")){
                say(engine.update());need(engine.prefs.getLong("confirmed",0)>0,"Time");
                say(engine.version());
            }else if(suite.equals("surface")||suite.equals("private")){
                privateUi=suite.equals("private");surface();
            }
            else if(suite.equals("jobs")||suite.equals("auto")){
                android.content.SharedPreferences p=engine.prefs;
                long began=p.getLong("job-start",0),end=p.getLong("job-complete",0);
                int active=p.getInt("job-channels",0);
                JobScheduler jobs=engine.app.getSystemService(JobScheduler.class);
                for(int id:new int[]{Refresh.ENGINE,Refresh.FEED,Refresh.APPS}){
                    JobInfo j=jobs.getPendingJob(id);
                    need(j!=null&&j.isPersisted()&&j.isPeriodic(),"Required periodic job");
                    need(j.getIntervalMillis()==(id==Refresh.FEED?6:24)*Refresh.HOUR,"Job spacing");
                    if(id!=Refresh.APPS)need(j.getRequiredNetwork()!=null,"Network required");
                }
                say("PASS  Periodic 24 h engine, 6 h definitions, 24 h charging scan");
                say("Most recent automatic job "+p.getInt("job-id",0)+" channels "+active+" confirmed "+(began>0&&end>=began));
                say("Engine "+p.getString("engine-active",Catalog.BASE)+" verified "+Patches.current(p,System.currentTimeMillis()));
                say("Daily "+p.getInt("daily",0)+" confirmed "+(p.getLong("confirmed",0)>0&&p.getLong("confirmed",0)>=p.getLong("attempt",0))+" · due "+engine.due());
                if(suite.equals("auto")){
                    need(began>0&&end>=began&&active>0,"No saved automatic completion");
                    if((active&2)>0)need(p.getLong("engine-ok",0)>=began&&p.contains("engine-slot"),"Engine not activated automatically");
                    if((active&1)>0)need(p.getLong("confirmed",0)>=began,"Definitions not verified automatically");
                }
            }
            else if(suite.equals("pause")){
                need(Build.SUPPORTED_ABIS[0].equals("x86_64")&&Build.HARDWARE.equals("ranchu"),"Lab test only");
                Engine.Verdict result=Engine.queue.submit(()->{
                    Engine.Verdict v=engine.apps(false,ScanMode.STANDARD,s->{
                        if(s.startsWith("Full check completed")&&!engine.cancelled){
                            int saved=engine.prefs.getInt("apps-progress",-1);
                            int planned=engine.prefs.getInt("apps-planned",0);
                            need(saved>0&&planned>saved,"At least two queued files required for this test");
                            engine.pauseReason="Three-hour window reached.";
                            engine.cancel();
                        }
                    });
                    Refresh.recordApps(getTargetContext(),v);
                    return v;
                }).get();
                SharedPreferences p=engine.prefs;
                need(engine.cancelled&&result.complete>0&&result.complete<result.total,"Interrupted totals");
                need(result.text.contains(engine.pauseReason),"Pause reason");
                need(p.getBoolean("apps-partial",false)&&result.unreadable>0,"Unfinished checks stay partial");
                need(!p.contains("apps-start")&&!p.contains("apps-progress")&&!p.contains("apps-planned"),"No stale progress");
                need(p.getInt("apps-complete",-1)==result.complete&&p.getInt("apps-total",-1)==result.total,"Saved progress");
                need(Status.state(getTargetContext(),p,true,System.currentTimeMillis())!=0,"No all-clear on pause");
                say("PASS  Saved "+result.complete+" of "+result.total+" before stop, "+result.unreadable+" still to check");
            }
            else if(suite.equals("readback")){
                SharedPreferences p=engine.prefs;
                need(p.getLong("apps-check",0)>0&&!p.contains("apps-start"),"Saved completion");
                need(p.getInt("apps-feed",0)>0,"Saved definition number");
                need(!p.getString("apps-result","").isEmpty(),"Saved app report");
                boolean partial=p.getBoolean("apps-partial",false);
                int signal=Status.state(getTargetContext(),p,true,System.currentTimeMillis());
                if(partial&&signal==0)throw new AssertionError("Missing signal");
                need(signal>=0&&signal<=4,"Status");
                say("Persisted app scan  ·  Partial "+partial+"  ·  Shield "+signal+"  ·  Daily "+p.getInt("apps-feed",0));
            }
            else if(suite.equals("apps")||suite.equals("extended")||suite.equals("large")){
                ScanMode mode=suite.equals("large")?ScanMode.LARGE:suite.equals("extended")?ScanMode.EXTENDED:ScanMode.STANDARD;
                long began=android.os.SystemClock.elapsedRealtime();
                Engine.Verdict v=Engine.queue.submit(()->{
                    Engine.Verdict report=engine.apps(false,mode,s->{
                        if(s.contains("Preparing")||s.startsWith("Checking app files")||s.startsWith("Full check")||s.startsWith("Inspecting app components"))say(s+"  +"+((android.os.SystemClock.elapsedRealtime()-began)/1000)+"s");
                    });
                    Refresh.recordApps(getTargetContext(),report);
                    return report;
                }).get();
                say("Visible app files scanned "+v.scanned+", flagged "+v.matches+", incomplete "+v.unreadable);
                for(String part:v.text.split("\n"))if(part.matches("^[0-9]+ (files? |remain |recently |packages? |of |reached |contained |could |APK ).*"))say(part);
                need(v.scanned>0||v.text.contains("recently checked"),"No app files scanned");
                need(!engine.prefs.contains("apps-start"),"Completion saved");
                need(engine.prefs.getBoolean("apps-partial",false)==(v.unreadable>0),"Partial state");
                need(engine.prefs.getString("apps-result","").equals(v.text),"Saved result");
            }else throw new IllegalArgumentException("Suite");
            pass=true;
        }catch(Throwable failure){
            StringWriter message=new StringWriter();
            failure.printStackTrace(new PrintWriter(message));
            say(message.toString().substring(0,Math.min(1200,message.toString().length())));
            if(!suite.equals("apps")&&!suite.equals("extended")&&!suite.equals("large"))say("Tool  "+engine.last.substring(0,Math.min(1800,engine.last.length())));
        }finally{
            if(privateUi)display.close();else if(h!=null)ui(()->h.finishAndRemoveTask());
            results.putString("stream",(pass?"PASS":"FAIL")+"  "+suite+"  ·  "+count+" assertions\n");finish(pass?Activity.RESULT_OK:Activity.RESULT_CANCELED,results);
        }
    }
}
