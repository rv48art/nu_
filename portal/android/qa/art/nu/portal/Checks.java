// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.portal;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.os.*;
import android.util.Base64;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.*;
import java.util.Locale;

/** Own guest and disposable Linux drive. No Android activity or UI automation is needed. */
public final class Checks extends Instrumentation implements Machine.Display {
    private interface Condition{boolean now();}
    private Context isolated;
    private Machine vm;
    private File temp;
    private long started;
    private String phase="starting";
    private int count=0;
    private volatile Boolean safe;
    private volatile String stage="";
    private boolean capture=true;
    private String mode;
    private volatile String requested;
    @Override public void shelf(String mode){requested=mode;}
    private void checkPicker(int x,int y,String target){
        requested=null;
        button("T "+x+" "+y,()->target.equals(requested),"Guest requested "+target);
    }
    private void checkCatalog(Context base){
        java.util.List<Apps.Entry> entries=Apps.readApps(base);
        java.util.Set<ComponentName> unique=new java.util.HashSet<>();
        java.util.Set<String> pins=new java.util.HashSet<>(java.util.Arrays.asList("art.nu.home","art.nu.guard","art.nu.oidar"));
        int games=0;
        for(Apps.Entry e:entries){
            String pkg=e.component.getPackageName();
            if("art.nu.portal".equals(pkg)||!unique.add(e.component))throw new AssertionError("Invalid launcher");
            if(pins.remove(pkg)){
                expect(base.getPackageManager().checkSignatures(pkg,"art.nu.portal")==android.content.pm.PackageManager.SIGNATURE_MATCH,"Matching app signature");
            }
            if(e.game)games++;
        }
        expect(pins.isEmpty(),"Signed auku_, Guard, Oidar");
        expect(games>0,"Installed games available");
        log("Visible Android launchers "+entries.size()+" including "+games+" in Games. All three nu_ shortcuts verified.");
    }
    private void online()throws Exception{
        apps();
        checkPicker(249,59,"ALL");
        checkPicker(416,60,"GAMES");
        checkPicker(420,820,"OIDAR");
        tap(256,812,"GUARD");
        int before=vm.jobCount;
        vm.post("T 141 538");
        await(()->vm.jobCount>before,50000,"Integrity check");
        expect(vm.jobStatus==0,"Linux file checks");SystemClock.sleep(430);
        shot("Guard");
        checkPicker(250,857,"GUARD");
        apps();tap(258,610,"ASK");checkPicker(369,146,"AUKU");
        tap(111,778,"ASK");shot("AskNews");
        beforeWeb("T 148 448","News");
        apps();tap(97,819,"WEB");beforeWeb("T 327 155","Connection");
        log("Verified Linux core files, HTTPS, RSS, nu_ actions and five host picker modes");
    }
    private void beforeWeb(String command,String name)throws Exception{
        phase=name;
        int n=vm.jobCount;
        vm.post(command);
        await(()->vm.jobCount>n,112000,"Web "+name);
        SystemClock.sleep(440);
        shot(name);
        if(vm.jobStatus!=0){
            log("Retrying "+name);
            nOnlineRetry(name);
        }
        expect(vm.jobStatus==0,"Linux HTTPS "+name);
    }
    private void nOnlineRetry(String name)throws Exception{
        int next=vm.jobCount;
        vm.post(name.equals("News")?"T 111 155":"T 321 155");
        await(()->vm.jobCount>next,112000,"Retry web "+name);
        SystemClock.sleep(400);shot(name+"Retry");
    }
    @Override public void onCreate(Bundle args){
        super.onCreate(args);
        mode=args==null?"":args.getString("suite","");
        capture=args==null||!"no".equals(args.getString("capture"));
        start();
    }
    private long now(){return SystemClock.elapsedRealtime();}
    private void emit(String line){
        Bundle b=new Bundle();b.putString("stream","\n"+line+"\n");sendStatus(1,b);
    }
    private void log(String s){emit("CHECK "+(now()-started)+" ms  "+s);}
    private void expect(boolean b,String name){
        if(!b)throw new AssertionError(name);count++;
    }
    private void await(Condition c,long timeout,String name){
        long end=now()+timeout;phase=name;
        while(!c.now()&&now()<end){
            if(Boolean.FALSE.equals(safe))throw new AssertionError("Linux stopped at "+stage);
            SystemClock.sleep(24);
        }
        expect(c.now(),name);
    }
    private void button(String command,Condition condition,String name){
        int frames=vm.frames;
        vm.post(command);
        await(()->vm.frames>frames&&condition.now(),20000,name);
        SystemClock.sleep(80);
    }
    private void tap(int x,int y,String view){
        button("T "+x+" "+y,()->vm.view.equals(view),"Open "+view);
    }
    private void signal(String command){button(command,()->true,"Input delivered");}
    private void home(){button("H",()->vm.view.equals("HOME"),"Home");}
    private void apps(){home();tap(418,930,"APPS");}
    private String checksum(Bitmap b)throws Exception{
        int[] row=new int[512];MessageDigest sha=MessageDigest.getInstance("SHA-256");
        for(int y=0;y<1024;y++){
            b.getPixels(row,0,512,0,y,512,1);
            for(int p:row){sha.update((byte)(p>>16));sha.update((byte)(p>>8));sha.update((byte)p);}
        }
        StringBuilder s=new StringBuilder();for(byte v:sha.digest())s.append(String.format(Locale.ROOT,"%02x",v&255));
        return s.toString();
    }
    private String shot(String name)throws Exception{
        Bitmap frame;
        synchronized(vm.bitmap){frame=vm.bitmap.copy(Bitmap.Config.ARGB_8888,false);}
        try{
            expect(frame.getWidth()==512&&frame.getHeight()==1024,"Frame geometry");
            int light=0;for(int y=0;y<1024;y+=3)for(int x=0;x<512;x+=3)if((frame.getPixel(x,y)&255)>120)light++;
            expect(light>90,"Visible guest controls");
            String digest=checksum(frame);
            if(capture){
                ByteArrayOutputStream data=new ByteArrayOutputStream();
                expect(frame.compress(Bitmap.CompressFormat.PNG,100,data),"Frame capture");
                String encoded=Base64.encodeToString(data.toByteArray(),Base64.NO_WRAP);
                for(int at=0;at<encoded.length();at+=7500){
                    emit("PNG "+name+" "+encoded.substring(at,Math.min(encoded.length(),at+7500)));
                }
            }
            log("Frame "+name+" "+digest);return digest;
        }finally{frame.recycle();}
    }
    private String type(String value){
        StringBuilder sb=new StringBuilder("K ");
        for(byte b:value.getBytes(StandardCharsets.UTF_8))sb.append(String.format(Locale.ROOT,"%02x",b&255));
        return sb.toString();
    }
    private void begin(int index){
        safe=null;
        long before=now();
        vm=new Machine(isolated,this);vm.boot();
        await(()->vm.ready&&vm.frames>0&&vm.view.equals("HOME"),200000,"Linux startup "+index);
        log("Session "+index+" ready after "+(now()-before)+" ms");
        SystemClock.sleep(550);
    }
    private void stop(){
        tap(397,51,"PORTAL");
        vm.post("T 221 752");
        await(()->safe!=null,30000,"Shutdown complete");
        expect(Boolean.TRUE.equals(safe),"Unmount and safe power-off");
        log("Private ext4 unmounted and Linux powered off");
        vm=null;
    }
    private void runShell(String line){
        int count=vm.jobCount;
        tap(140,848,"TERMINAL");
        expect(vm.acceptsText,"Keyboard focus");
        signal(type(line));
        vm.post("E");
        await(()->vm.jobCount>count,118000,"Linux subprocess");
        expect(vm.jobStatus==0,"Successful command");
        SystemClock.sleep(330);
    }
    private void runStudio(){
        int before=vm.jobCount;
        vm.post("T 81 208");
        await(()->vm.jobCount>before,36000,"nu_ program");
        expect(vm.jobStatus==0,"nu_ executed");
        SystemClock.sleep(320);
    }
    private void verifyFaults(File dir)throws Exception{
        File prev=new File(dir,"home.ext4");
        expect(Disk.isHome(prev),"Private volume identity");
        try(Disk disk=new Disk(isolated)){
            expect(Disk.matches(disk.kernel,Images.LINUX,Images.LINUX_BYTES),"Kernel authenticity");
            expect(Disk.matches(disk.firmware,Images.SBI,Images.SBI_BYTES),"SBI authenticity");
            expect(Disk.matches(disk.rom,Images.ROM,Images.ROM_BYTES),"Immutable root system authenticity");
            expect(!Disk.matches(disk.home,Images.STORE,Images.STORE_BYTES),"New data persisted");
        }
        // Destructive negative fixtures stay under this test's brand new disposable cache.
        if(!temp.getCanonicalFile().equals(dir.getParentFile())||!temp.getName().startsWith("nuqa-"))throw new SecurityException();
        try(RandomAccessFile r=new RandomAccessFile(prev,"rw")){r.setLength(17);}
        boolean rejected=false;
        try(Disk disk=new Disk(isolated)){disk.prepare();}catch(Disk.Problem expected){rejected=true;}
        expect(rejected&&prev.length()==17,"Short disk must be preserved");
        expect(prev.delete(),"Remove QA fixture");
        rejected=false;
        try(Disk disk=new Disk(isolated)){disk.prepare();}catch(Disk.Problem expected){rejected=true;}
        expect(rejected&&!prev.exists(),"Never reseed a missing disk");
        log("Damaged and missing test disks both rejected without replacement");
    }
    private void suite()throws Exception{
        Context base=getTargetContext();
        expect("art.nu.portal".equals(base.getPackageName()),"App identity");
        String[] grants=base.getPackageManager().getPackageInfo(base.getPackageName(),android.content.pm.PackageManager.GET_PERMISSIONS).requestedPermissions;
        expect(grants!=null&&grants.length==2&&java.util.Arrays.asList(grants).contains(android.Manifest.permission.INTERNET)
            &&java.util.Arrays.asList(grants).contains(android.Manifest.permission.ACCESS_NETWORK_STATE),"Network only");
        checkCatalog(base);
        int route=art.nu.policy.Vpn.read(base);
        expect(route>=0&&route<=4,"Portal route policy range");
        expect(art.nu.policy.Vpn.classify(base,true,true,true,true)==4,"Portal policy present");
        log("Portal network "+art.nu.policy.Vpn.title(route)+" · verified WireGuard "+(art.nu.policy.Vpn.client(base)!=null));
        if("vpn".equals(mode)){
            expect(art.nu.policy.Vpn.client(base)!=null,"Verified WireGuard launch");
            expect(art.nu.policy.Vpn.settings(base)!=null,"Android VPN settings");
            return;
        }
        Paint paint=new Paint();
        paint.setTextSize(34);
        NuType faces=NuType.get(base);
        for(Typeface face:new Typeface[]{faces.mono,faces.regular,faces.semibold,faces.bold}){
            paint.setTypeface(face);
            for(int id=0;id<=285;id++){
                if(id>28&&id<256)continue;
                expect(paint.hasGlyph(Character.toString((char)(0xe000+id))),"nu_ instruction type coverage");
            }
        }
        paint.setTypeface(faces.mono);
        expect(faces.mono.getWeight()==400&&paint.measureText("iii")==paint.measureText("WWW"),"Matching mono advances");
        expect(faces.regular.getWeight()==400&&faces.semibold.getWeight()==600&&faces.bold.getWeight()==700,"nu_ Round weights");
        log("nu_ Mono 400 and nu_ Round weights 400, 600, 700. All 59 symbols rendered by each Android face.");
        expect(processIs64Bit(),"64-bit runtime");
        File cache=base.getCacheDir().getCanonicalFile();
        temp=Files.createTempDirectory(cache.toPath(),"nuqa-").toFile().getCanonicalFile();
        expect(cache.equals(temp.getParentFile())&&!base.getNoBackupFilesDir().getCanonicalFile().equals(temp),"Disposable storage only");
        isolated=new ContextWrapper(base){
            @Override public Context getApplicationContext(){return this;}
            @Override public File getNoBackupFilesDir(){return temp;}
        };
        File dir=new File(temp,"portal");
        expect(!dir.exists(),"Begin with a clean QA disk");
        log("Android "+Build.VERSION.RELEASE+" API "+Build.VERSION.SDK_INT+" "+Build.SUPPORTED_ABIS[0]+"  isolated private disk");
        begin(1);
        shot("Home");
        tap(413,939,"APPS");shot("Apps");
        tap(420,444,"SYSTEM");shot("System");
        vm.pause(true);SystemClock.sleep(750);int before=vm.frames;
        SystemClock.sleep(1550);
        expect(vm.frames==before,"Background pause");
        vm.pause(false);
        await(()->vm.frames>before,10000,"Resume");
        log("Background pause and resume verified");
        apps();tap(98,215,"TERMINAL");
        runShell("id && uname -r && cat /etc/os-release");
        shot("Terminal");
        runShell("test $(id -u) = 1000 && test ! -w /init && grep -q '/ squashfs ro' /proc/mounts && test ! -w /dev/ttyS0 && test ! -w /dev/fb0 && test ! -e /sdcard && test ! -e /data && test -e /proc/net/tcp && grep -q eth0 /proc/net/route");
        log("Guest shell at UID 1000. No Android paths, serial or framebuffer write access. TCP and virtual Ethernet present.");
        online();
        apps();tap(251,218,"STUDIO");
        runStudio();shot("Run");
        int converted=vm.jobCount;
        tap(251,206,"STUDIO");
        await(()->vm.jobCount>converted,45000,"Convert to symbols");
        expect(vm.jobStatus==0,"Symbols conversion");
        runStudio();SystemClock.sleep(2240);shot("Symbols");
        apps();tap(255,684,"ASK");tap(119,707,"ASK");shot("Ask");
        apps();tap(242,452,"CALCULATOR");
        tap(311,627,"CALCULATOR");tap(421,548,"CALCULATOR");tap(81,547,"CALCULATOR");tap(354,842,"CALCULATOR");shot("Calculator");
        apps();tap(93,684,"APPEARANCE");
        String baseFont=shot("Mono");
        tap(350,304,"APPEARANCE");expect(!baseFont.equals(shot("Round")),"Selectable round font");
        tap(126,304,"APPEARANCE");expect(baseFont.equals(shot("Default")),"Restored nu_ Mono");
        tap(187,489,"APPEARANCE");tap(255,668,"APPEARANCE");shot("Colour");
        tap(61,496,"APPEARANCE");tap(61,668,"APPEARANCE");
        apps();tap(95,447,"NOTES");
        String empty=shot("Empty");
        tap(106,222,"NOTES");expect(vm.acceptsText,"Notes keyboard");
        signal(type("This note survived a Linux reboot."));
        signal("I");
        SystemClock.sleep(1550);
        String note=shot("Note");expect(!note.equals(empty),"Written note visible");
        apps();signal("L 253 213");home();shot("Shortcut");
        tap(407,63,"PORTAL");shot("Return");
        tap(252,853,"HOME");
        stop();
        begin(2);
        shot("NextBoot");
        tap(99,733,"STUDIO");shot("Pinned");
        apps();tap(95,442,"NOTES");
        String saved=shot("Reopened");
        expect(saved.equals(note),"Same note after another boot");
        apps();tap(96,216,"TERMINAL");
        runShell("grep -Fqx 'This note survived a Linux reboot.' Note.txt && cat Note.txt");
        shot("Disk");
        if("deep".equals(mode)){
            runShell("nu_ Main.nu --native");
            shot("Compiler");
        }
        apps();tap(252,218,"STUDIO");tap(426,203,"PROGRAMS");shot("Programs");
        tap(165,596,"READER");shot("Source");
        button("B",()->vm.view.equals("PROGRAMS"),"Back to programs");
        tap(128,372,"READER");tap(228,852,"STUDIO");
        runStudio();SystemClock.sleep(2190);shot("Count");
        tap(427,201,"PROGRAMS");tap(107,201,"READER");tap(220,845,"STUDIO");
        tap(80,338,"STUDIO");
        expect(vm.acceptsText,"Source keyboard");
        signal(type("push \"nu_ on Linux\"\nprint\npush 26\npush 16\nadd\nprint\nhalt\n"));
        signal("I");
        runStudio();SystemClock.sleep(1820);shot("Custom");
        apps();tap(417,230,"FILES");shot("Files");
        apps();tap(99,222,"TERMINAL");
        runShell("test -s Program-001.nu && test -s Program-002.nu && test \"$(nu_ Main.nu --native | tail -1)\" = 42 && echo 'Backup and arithmetic passed'");
        shot("ProgramCheck");
        log("Program copies, backups and edited nu_ arithmetic verified");
        home();stop();verifyFaults(dir);
    }
    private static boolean processIs64Bit(){return android.os.Process.is64Bit();}
    private void cleanup(){
        if(temp==null||!temp.getName().startsWith("nuqa-"))return;
        try{
            if(!getTargetContext().getCacheDir().getCanonicalFile().equals(temp.getCanonicalFile().getParentFile()))return;
            File dir=new File(temp,"portal");
            if(!dir.equals(dir.getCanonicalFile()))return;
            for(String s:new String[]{"system.squashfs","system.squashfs.preparing","Image","fw_jump.bin","home.ext4","installed","session.lock","Image.preparing","fw_jump.bin.preparing","home.ext4.preparing"}){
                new File(dir,s).delete();
            }
            dir.delete();temp.delete();
        }catch(IOException ignored){}
    }
    @Override public void onStart(){
        started=now();
        String error=null;
        try{suite();}
        catch(Throwable e){
            error=e.getClass().getSimpleName()+" at "+phase;
            if(e instanceof AssertionError)error+=" / "+e.getMessage();
        }
        if(vm!=null&&vm.ready){
            vm.post("Q");
            for(int n=0;n<150&&safe==null;n++)SystemClock.sleep(100);
        }
        if(vm==null||safe!=null)cleanup();
        Bundle out=new Bundle();
        if(error==null&&temp!=null&&temp.exists())error="QA fixture cleanup";
        out.putString("stream","\n"+(error==null?"PASS  Portal · "+count+" assertions":("FAIL  "+error))+"\n");
        finish(error==null?Activity.RESULT_OK:Activity.RESULT_CANCELED,out);
    }
    @Override public void stage(String next){stage=next;log(next);}
    @Override public void screen(){}
    @Override public void keyboard(boolean open){}
    @Override public void closed(boolean clean,String explanation){safe=clean;if(!clean)log("Error · "+explanation);}
}
