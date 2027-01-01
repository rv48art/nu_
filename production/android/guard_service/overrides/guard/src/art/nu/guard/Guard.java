// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import art.nu.policy.Vpn;
import android.app.*;
import android.app.job.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.os.*;
import android.provider.Settings;
import android.text.format.DateFormat;
import android.view.*;
import android.widget.*;
import java.util.*;
import static android.view.Gravity.*;

public final class Guard extends Ui {
    SharedPreferences status;
    Engine active;
    String info="";
    String version="";
    boolean openingSettings;
    static final int PICK=20;
    interface Task {String run(Engine e)throws Exception;}
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        status=getSharedPreferences("guard",MODE_PRIVATE);
        if(Build.VERSION.SDK_INT>=33)detachBack=SystemBack.attach(this);
        Refresh.schedule(this);Refresh.alerts(this);
        home();
        run("Checking local definitions",e->{
            e.setup();version=e.version();
            int due=e.due();
            if(due!=0){
                android.net.ConnectivityManager cm=getSystemService(android.net.ConnectivityManager.class);
                if(cm!=null&&cm.getActiveNetwork()==null){
                    Refresh.catchUp(this);
                    return "Offline · Waiting for a connection to check updates.";
                }
                progress(e,"Checking for updates");return e.maintain(due);
            }
            return "";
        });
    }
    void progress(Engine engine,String s){
        main.post(()->{if(!isDestroyed()&&active==engine){info=s;if(page.equals("home")){TextView text=body.findViewWithTag("job");if(text!=null)text.setText(info);else home();}}});
    }
    void run(String label,Task task){
        if(active!=null){note("A task is running");return;}
        Engine engine=new Engine(this);active=engine;
        info=label;home();
        Engine.queue.execute(()->{
            String message;
            try{message=task.run(engine);}
            catch(Exception|OutOfMemoryError error){
                if(!engine.cancelled&&error instanceof java.io.IOException)Refresh.retry(this);
                String why=error.getMessage();
                message=!engine.pauseReason.isEmpty()?"Paused. "+engine.pauseReason:engine.cancelled?"Stopped":error instanceof java.io.IOException&&why!=null&&!why.contains("/")&&why.length()<145?
                    why:"Could not finish. Check storage and retry.";
            }
            final String result=message;
            main.post(()->{
                if(active!=engine||isDestroyed())return;active=null;info=result;
                if(page.equals("home"))home();
            });
        });
    }
    @Override public void onDestroy(){
        if(active!=null)active.cancel();
        if(detachBack!=null){detachBack.run();detachBack=null;}
        if(comparing!=null)comparing.interrupt();
        main.removeCallbacksAndMessages(null);super.onDestroy();
    }
    @Override protected void onResume(){
        super.onResume();
        if("vpn".equals(page)){vpn();return;}
        if(openingSettings||(active==null&&"home".equals(page))){openingSettings=false;home();}
    }
    String date(long t){
        if(t<=0)return "Not yet confirmed";
        Date d=new Date(t);return DateFormat.getMediumDateFormat(this).format(d)+" · "+DateFormat.getTimeFormat(this).format(d);
    }
    boolean planned(int id){
        JobScheduler j=getSystemService(JobScheduler.class);
        return j!=null&&j.getPendingJob(id)!=null;
    }
    boolean playAvailable(){
        return play().resolveActivity(getPackageManager())!=null;
    }
    Intent play(){return new Intent("com.google.android.gms.settings.VERIFY_APPS_SETTINGS").setPackage("com.google.android.gms");}
    void playProtect(){
        openingSettings=true;
        if(!start(play())&&!start(new Intent(Settings.ACTION_SECURITY_SETTINGS)))note("Review security in Android settings");
    }
    static String freshness(long now,long published,long confirmed,long attempted,boolean old){
        if(old)return "Engine update needed";
        if(published<=0)return "Check definitions";
        if(published>now+5*60000||confirmed>now+5*60000)return "Check device time";
        if(now-published>72*Refresh.HOUR)return "Definitions are stale";
        if(confirmed<=0)return "Offline definitions";
        if(attempted>confirmed||now-confirmed>24*Refresh.HOUR)return "Check updates";
        return "Definitions current";
    }
    void appearance(){
        screen("appearance",this::settings);heading("Appearance","Shield","Guard",this::home);
        TextView a=label("nu_ Guard",32,fg,true);add(a);gap(6);
        hint("Text and UI colours are stored separately for each background.");
        gap(15);pair(white?"Black":"✓  Black",()->paper(false),white?"✓  White":"White",()->paper(true));
        for(boolean ui:new boolean[]{false,true}){
            section(ui?"UI colour":"Text colour");
            LinearLayout strip=row();String[] names={"Mono","Sky","Mint","Apricot","Pink","Violet"};
            int[] inks=white?new int[]{0xff000000,0xff064b88,0xff006249,0xff923200,0xff9a164c,0xff553391}:
                new int[]{0xffffffff,0xff91d6ff,0xff8ef0c8,0xffffbf89,0xffffadcd,0xffc7b1ff};
            String key=(ui?"ui.":"text.")+(white?"day":"night");
            for(int i=0;i<inks.length;i++){
                final int color=inks[i];
                FrameLayout touch=new FrameLayout(this);
                View v=(ui?accent:fg)==color?glyph("Check",21,bg):new View(this);
                v.setBackground(shape(color,30,0));
                touch.addView(v,new FrameLayout.LayoutParams(dp(width()<350?34:39),dp(width()<350?34:39),CENTER));
                button(touch,(ui?"UI ":"Text ")+names[i],Color.TRANSPARENT,24,0,()->{
                    prefs.edit().putInt(key,color).apply();colors();appearance();
                });
                strip.addView(touch,wt(53,1));
            }
            add(strip);
        }
        gap(20);LinearLayout item=row();pad(item,16,14);
        item.addView(glyph("Shield",27,accent),lp(32,32));space(item,12);
        grow(item,label("nu_ Guard",18,fg,true));
        item.addView(glyph("Arrow",20,accent),lp(28,32));
        item.setBackground(shape(panel,18,line));add(item);gap(22);
        pair("Reset",()->{
            prefs.edit().remove("paper").remove("text.day").remove("text.night").remove("ui.day").remove("ui.night").apply();
            colors();appearance();
        },"Done",this::home);
        gap(17);hint("Appearance applies to nu_ Guard. Your Android launcher keeps its own settings.");
    }
    void paper(boolean value){prefs.edit().putBoolean("paper",value).apply();colors();appearance();}
    static final class Coverage {
        final int complete,total;
        Coverage(int a,int b){complete=a;total=b;}
        boolean hasCount(){return complete>=0&&total>0&&complete<=total&&total<1000000;}
        static Coverage read(SharedPreferences p){
            if(p.contains("apps-total"))return new Coverage(p.getInt("apps-complete",-1),p.getInt("apps-total",-1));
            // Older signed versions wrote one aggregate line, never read app names.
            String prior=p.getString("apps-result","");
            java.util.regex.Matcher m=java.util.regex.Pattern.compile("(?m)^([0-9]{1,6}) of ([0-9]{1,6}) app file checks complete, including recent results\\.$").matcher(prior);
            if(m.find())return new Coverage(Integer.parseInt(m.group(1)),Integer.parseInt(m.group(2)));
            return new Coverage(-1,-1);
        }
    }
    final class Dial extends View {
        final Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG);
        final Coverage count;
        final boolean live;
        Dial(Coverage c,boolean ready){super(Guard.this);count=c;live=ready;setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);}
        @Override public void onDraw(Canvas canvas){
            float d=Math.min(getWidth(),getHeight());
            canvas.save();canvas.translate(getWidth()/2f,getHeight()/2f);
            pen.setStyle(Paint.Style.STROKE);pen.setStrokeWidth(d*.035f);pen.setStrokeCap(Paint.Cap.ROUND);
            float r=d*.448f;
            for(int i=0;i<48;i++){
                pen.setColor(live&&count.hasCount()&&(long)i*count.total<48L*count.complete?accent:Art.blend(bg,accent,.24f));
                canvas.drawLine(0,-r,0,-r+d*.053f,pen);canvas.rotate(7.5f);
            }
            pen.setStrokeWidth(d*.015f);pen.setColor(Art.blend(bg,accent,.16f));r=d*.34f;
            canvas.drawCircle(0,0,r,pen);
            if(live&&count.hasCount()){
                pen.setColor(accent);canvas.drawArc(-r,-r,r,r,-90,360f*count.complete/count.total,false,pen);
            }
            canvas.restore();
        }
    }
    void metric(LinearLayout parent,String name,String value,String detail){
        LinearLayout cell=col();
        add(cell,tag(name));space(cell,5);
        TextView amount=label(value,width()<355?19:22,fg,true);amount.setLetterSpacing(-.024f);
        add(cell,amount);space(cell,5);add(cell,label(detail,13,sub,false));
        grow(parent,cell);
    }
    String since(long epoch,long now){
        long seconds=Patches.age(epoch,now);
        if(seconds<0)return "Unconfirmed";
        if(seconds<60)return "Just now";
        if(seconds<3600)return seconds/60+" min ago";
        if(seconds<86400)return seconds/3600+" h ago";
        long d=seconds/86400;
        return d+(d==1?" day ago":" days ago");
    }
    void dashboard(long now,long updated,long published,long attempt){
        boolean automatic=planned(Refresh.ENGINE)&&planned(Refresh.FEED);
        int state=Status.state(this,status,automatic,now);
        String feed=freshness(now,published,updated,attempt,status.getBoolean("outdated",false));
        boolean online=Patches.current(status,now);
        String headline=state==3?"Review detection":state==2?"Updates paused":state==1?
            (!feed.equals("Definitions current")?feed:"Check engine"):state==4?
            (Engine.coverageExpired(status)?"Recheck apps":"Check scan coverage"):"Scanner updated";
        LinearLayout card=col();
        pad(card,width()<350?14:18,18);card.setBackground(shape(panel,26,line));
        LinearLayout top=row();
        Coverage c=Coverage.read(status);
        boolean interrupted=status.contains("apps-start");
        boolean stale=Engine.coverageExpired(status);
        boolean known=c.hasCount()&&!stale&&!interrupted;
        FrameLayout circle=new FrameLayout(this);
        circle.addView(new Dial(c,known),new FrameLayout.LayoutParams(ALL,ALL));
        circle.addView(glyph(state==3?"Info":"Shield",36,accent),new FrameLayout.LayoutParams(ALL,ALL));
        int size=width()<355?74:88;
        top.addView(circle,lp(size,size));space(top,14);
        LinearLayout details=col();
        TextView title=label(headline,width()<350?20:23,fg,true);title.setLetterSpacing(-.03f);
        title.setAccessibilityHeading(true);
        add(details,title);space(details,6);
        String caption=state==3?"Open the finding below":interrupted?"App check unfinished":
            stale?"Definitions or engine changed":!c.hasCount()?"No app counts yet":c.complete+" of "+c.total+" app files checked";
        add(details,label(caption,14,sub,false));
        if(c.hasCount()&&!interrupted){space(details,3);add(details,label("Last scan · "+since(status.getLong("apps-check",0),now),12,sub,false));}
        grow(top,details);add(card,top);space(card,15);rule(card);space(card,16);
        LinearLayout columns=row();
        String engine=status.getString("engine-active",Catalog.BASE);
        metric(columns,"Engine",engine,online?since(status.getLong("engine-ok",0),now):"Check due");
        space(columns,9);
        int daily=status.getInt("daily",0);
        metric(columns,"Definitions",daily>0?Integer.toString(daily):"—","Definitions current".equals(feed)?since(updated,now):"Check due");
        add(card,columns);add(card);
        if(!online&&status.contains("engine-failure")){gap(11);hint(status.getString("engine-failure","Engine verification failed."));}
        if(state==3){gap(11);add(pill("Review finding",true,()->{
            View item=body.findViewWithTag("finding");if(item!=null)scroll.smoothScrollTo(0,item.getTop());
        }));}
        if(!info.isEmpty()){
            gap(12);TextView text=label(info,14,fg,false);text.setTag("job");pad(text,14,12);
            text.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            text.setBackground(shape(panel,16,line));add(text);
        }
        gap(15);
        if(active==null){
            add(pill("Check installed apps",true,this::apps));gap(9);
            LinearLayout actions=row();
            grow(actions,pill("Scan a file",false,this::select));space(actions,10);
            grow(actions,pill("Update now",false,()->run("Checking for updates",Engine::update)));add(actions);
            gap(12);option("Apps","Scan coverage",c.hasCount()&&!stale&&!interrupted&&c.total>c.complete?
                (c.total-c.complete)+" remaining · Review large apps":"Last report and extended checks",this::coverage);
            if(ProductIntegrity.INDEX.isFile())option("Shield","Verify original OS apps",
                "Compare every supplied APK with the OS catalogue. Malware scanning is separate.",this::verifyOriginals);
        }else add(pill("Stop",false,()->{if(active!=null){active.cancel();info="Stopping…";home();}}));
        option("Switch","Update history",automatic?"Automatic · Daily engine and 6-hour definitions":"Review your settings",this::updates);
    }
    void vpn(){
        screen("vpn",this::home);heading("VPN","Shield","Guard",this::home);
        int state=Vpn.read(this);
        add(label(Vpn.title(state),25,fg,true));gap(8);
        hint(state==0?"Could not read the current network. Check Android settings.":
             state==1?"Guard has no active network. Reconnect and check again.":
             state==2?"Android does not report a VPN for Guard’s current connection.":
             state==3?"Android reports a VPN for Guard. Internet access has not been validated.":
             "Android reports a VPN for Guard and has validated Internet access.");
        gap(15);add(pill("Check again",false,this::vpn));
        section("WireGuard");
        boolean installed=Vpn.client(this)!=null;
        hint(installed?"Import a trusted profile or scan its QR code in WireGuard. Turn on the tunnel and approve Android’s VPN prompt.":
            "Install the official WireGuard app from wireguard.com/install or manage an existing VPN in Settings.");
        gap(12);
        if(installed){
            add(pill("Open WireGuard",true,()->{
                Intent i=Vpn.client(this);if(i==null||!start(i))note("Cannot verify or open WireGuard");
            }));gap(9);
        }
        add(pill("Android VPN settings",!installed,()->{
            Intent i=Vpn.settings(this);if(i==null||!start(i))note("Open Network & Internet in Settings");
        }));
        section("Coverage");
        hint("This check covers Guard only. A local filter can also appear as a VPN. Review the tunnel handshake, routes and excluded apps in your VPN client.");
        gap(10);hint("Only one VPN can run in a profile. Check the connection before choosing Always-on VPN or blocking other traffic.");
        gap(10);hint("Guard never reads your VPN keys, scans your QR code or contacts a public IP checker.");
    }
    private Runnable detachBack;
    private static final class SystemBack {
        static Runnable attach(Guard activity){
            android.window.OnBackInvokedDispatcher d=activity.getOnBackInvokedDispatcher();
            android.window.OnBackInvokedCallback callback=activity::back;
            d.registerOnBackInvokedCallback(android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT,callback);
            return ()->d.unregisterOnBackInvokedCallback(callback);
        }
    }
    private ReleaseStatus comparison=ReleaseStatus.baseline();
    private Thread comparing;
    private Runnable returnFromVersions;
    private void updateVersions(){
        if(comparing!=null||isDestroyed()||isFinishing())return;
        comparing=new Thread(()->{
            ReleaseStatus read=ReleaseStatus.load();
            if(Thread.currentThread().isInterrupted())return;
            main.post(()->{
                if(isDestroyed()||isFinishing())return;
                comparing=null;comparison=read;
                if(page.equals("versions"))versions(returnFromVersions);
                else if(page.equals("home"))home();
            });
        },"nu-guard-release-information");
        comparing.start();
        versions(returnFromVersions);
    }
    private void versionRow(boolean system,String value,String guide){
        String ref=guide!=null?guide:system?ReleaseStatus.BASE_DATE:ReleaseStatus.BASE_FF;
        LinearLayout cell=col();
        pad(cell,17,14);cell.setBackground(shape(panel,21,line));
        add(cell,tag(system?"Android security patch":"Firefox for Android"));
        space(cell,7);
        String version=value==null?"Unknown":value;
        add(cell,mono(version,23,fg));
        space(cell,4);
        String state=ReleaseStatus.status(this,system,value,ref,guide!=null);
        add(cell,label(state,15,fg,true));space(cell,4);
        String label=system?"Bulletin":"Stable";
        add(cell,label(label+"  "+ref+"  ·  "+(guide==null?"Saved":"Online"),13,sub,false));
        add(cell);
    }
    void versions(Runnable origin){
        returnFromVersions=origin;
        screen("versions",origin);heading("Release check","Settings","Device security",this::device);
        versionRow(true,ReleaseStatus.devicePatch(),comparison.patch);
        gap(9);
        versionRow(false,ReleaseStatus.installedFirefox(this),comparison.browser);
        gap(14);
        if(comparing!=null)hint("Checking official sites…");
        else add(pill(comparison.finished==0?"Check online":"Check again",true,()->ask("Check public releases?",
            "Read the Android security bulletin at source.android.com and the stable browser version at product-details.mozilla.org. These sites receive a standard network request. No installed versions or device identifiers are sent. No apps are installed.",
            "Check online",this::updateVersions)));
        gap(11);
        if(comparison.finished>0){
            hint("Checked · "+date(comparison.finished));
            if(comparison.patch==null||comparison.browser==null){
                gap(5);hint("Some sources could not be verified. Saved values are marked above.");
            }
        }
        if(comparison.patch==null||comparison.browser==null)hint("Saved references · "+ReleaseStatus.SNAPSHOT);
        gap(8);
        hint("A date alone cannot confirm every fix. Your device maker supplies Android updates. The emulator needs a new system build.");
        section("Antivirus");
        option("Switch","Guard updates","Engine and definition history",this::updates);
        option("Shield","Device security","Open system update settings",this::device);
        gap(12);
        hint("Android Security Bulletins · source.android.com\nFirefox · product-details.mozilla.org");
    }
    void updates(){
        screen("updates",this::home);heading("Update history","Settings","Settings",this::settings);
        add(label("ClamAV "+status.getString("engine-active",Catalog.BASE),26,fg,true));gap(7);
        boolean managed=status.contains("engine-slot")&&!status.getBoolean("engine-repair",false);
        hint(managed?"Verified engine libraries from the signed Termux channel.":"Using the scanner bundled in nu_ Guard.");
        option("Info","Release check","Compare system and browser versions",()->versions(this::updates));
    section("Engine");
        hint("Last attempt · "+date(status.getLong("engine-attempt",0)));gap(5);
        hint("Verified · "+date(status.getLong("engine-ok",0)));gap(5);
        hint(planned(Refresh.ENGINE)?"Checks daily while connected and battery is healthy.":"Automatic checks paused or unavailable.");
        if(status.contains("engine-failure")){gap(10);hint(status.getString("engine-failure","Check the engine."));}
        section("Daily definitions   /   "+status.getInt("daily",0));
        hint("Published · "+date(status.getLong("published",0)));gap(5);
        hint("Last attempt · "+date(status.getLong("attempt",0)));gap(5);
        hint("Confirmed · "+date(status.getLong("confirmed",0)));gap(5);
        if(status.contains("feed-failure")){hint(status.getString("feed-failure","Check definitions."));gap(7);}
        hint(planned(Refresh.FEED)?"Requests a check every six hours when online.":"Automatic checks paused or unavailable.");
        long last=status.getLong("job-start",0),end=status.getLong("job-complete",0);
        if(last>0){
            section("Last automatic check");
            int mask=status.getInt("job-channels",0);
            hint((mask==3?"Engine and definitions":mask==1?"Definitions":"Engine")+" · "+date(last));
            gap(5);hint(end>=last?"Check completed":"Completion unconfirmed");
        }
        if(planned(Refresh.RETRY)){gap(9);hint("A delayed retry is scheduled.");}
        gap(17);hint("Android can delay background work. Guard keeps the last working scanner if verification fails. Changing the supported ClamAV series requires an app upgrade.");
        gap(18);add(pill("Update now",true,()->run("Checking for updates",Engine::update)));
        gap(9);add(pill("Protection settings",false,this::settings));
    }
    @Override void home(){
        screen("home",null);
        LinearLayout bar=row();
        TextView word=label("nu_ Guard",27,fg,true);word.setLetterSpacing(-.04f);grow(bar,word);
        bar.addView(icon("Settings","Protection settings",this::settings),lp(48,48));add(bar);
        gap(23);
        long now=System.currentTimeMillis();
        long updated=status.getLong("confirmed",0),published=status.getLong("published",0),attempt=status.getLong("attempt",0);
        dashboard(now,updated,published,attempt);
        section("Android");
    option("Info","Release check",ReleaseStatus.status(this,true,ReleaseStatus.devicePatch(),
        comparison.patch==null?ReleaseStatus.BASE_DATE:comparison.patch,comparison.patch!=null)+" · OS and browser",()->versions(this::home));
        option("Switch","VPN",Vpn.title(Vpn.read(this)),this::vpn);
        option("Shield",playAvailable()?"Google Play Protect":"Android security","Review security settings on this device",this::playProtect);
        option("Apps","App scans",planned(Refresh.APPS)?"Daily while charging":"Paused or unavailable",this::settings);
        option("Info","Device security","Patch "+Build.VERSION.SECURITY_PATCH+"  ·  Android "+Build.VERSION.RELEASE,this::device);
        String last=status.getString("last-result","");
        if(status.getBoolean("pending",false)){
            section("Review detection");hint(date(status.getLong("alert-time",0)));gap(8);
            TextView found=label(status.getString("alert","Review the last finding."),14,fg,false);
            found.setTag("finding");found.setTextIsSelectable(true);add(found);gap(12);
            add(pill("Mark as reviewed",false,()->{
                status.edit().putBoolean("pending",false).putBoolean("findings",false)
                    .remove("alert").remove("alert-time").apply();
                NotificationManager m=getSystemService(NotificationManager.class);
                if(m!=null)m.cancel(Refresh.APPS);
                home();
            }));
            gap(8);hint("Reviewing clears the warning. It leaves files and apps untouched.");
            if(last.equals(status.getString("alert","")))last="";
        }
        if(!last.isEmpty()){
            section("Last local scan");hint(date(status.getLong("last-check",0)));gap(8);
            TextView results=label(last,14,fg,false);results.setTextIsSelectable(true);add(results);
        }
        String prior=status.getString("apps-result","");
        if(!prior.isEmpty()&&!prior.equals(last)&&!prior.equals(status.getString("alert",""))){
            section("Last app scan");hint(date(status.getLong("apps-check",0)));gap(8);
            TextView results=label(prior,14,fg,false);results.setTextIsSelectable(true);add(results);
        }
        if(Engine.coverageExpired(status)){gap(9);hint("The scanner or definitions changed since the app scan. Check apps again for the new version.");}
        gap(19);hint("Files stay on this device. Android controls when background jobs run. A recent definition date does not guarantee a safe file.");
    }
    void settings(){
        screen("settings",this::home);heading("Protection settings","Shield","Guard",this::home);
        boolean update=status.getBoolean("auto",true);
        boolean schedule=status.getBoolean("scheduled",true);
        boolean patch=status.getBoolean("engine-auto",true);
        option("Shield",patch?"Pause engine updates":"Resume engine updates","Daily signed ClamAV 1.5 patches on any network. Android may defer checks. A new series requires a compatible app.",()->flip("engine-auto",patch));
        option("Switch",update?"Pause definition updates":"Resume definition updates","Requests a signed update every 6 hours on any network. Data charges may apply.",()->flip("auto",update));
        option("Apps",schedule?"Pause scheduled scans":"Enable scheduled scans","Check visible app packages daily while charging. Resume saved progress. Recheck after new definitions, app changes or seven days.",()->flip("scheduled",schedule));
        NotificationManager m=getSystemService(NotificationManager.class);
        option("Info","Scan and update alerts",m!=null&&m.areNotificationsEnabled()?"Notifications enabled":"Notifications off",()->{
            if(Build.VERSION.SDK_INT>=33&&checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=PackageManager.PERMISSION_GRANTED){
                requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},110);
            }else{
                start(new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE,getPackageName()));
            }
        });
        option("Shield","Check engine","Verify the installed version and signed CVD files",()->run("Checking local engine",e->{e.setup();return e.version()+"\n"+e.verifySeeds();}));
        option("Sun","Appearance","Customize text, controls and background",this::appearance);
        option("Info","About protection","Data use, limits and open source",this::about);
        gap(20);hint("This emulator uses the Android Open Source Project. Enable notifications to see warnings outside Guard. New major or minor engine series require an app upgrade.");
    }
    void flip(String key,boolean value){
        status.edit().putBoolean(key,!value).apply();Refresh.schedule(this);if(!value)Refresh.catchUp(this);settings();
    }
    @Override public void onRequestPermissionsResult(int code,String[] names,int[] result){
        super.onRequestPermissionsResult(code,names,result);if(code==110)settings();
    }
    void device(){
        screen("device",this::home);heading("Device security","Shield","Guard",this::home);
        KeyguardManager keyguard=getSystemService(KeyguardManager.class);
        add(label(Build.MODEL,29,fg,true));gap(8);hint("Android "+Build.VERSION.RELEASE+"  ·  Patch level "+Build.VERSION.SECURITY_PATCH);
        option("Info","Release check","Android and Firefox versions",()->versions(this::device));
    section("System checks");
        option("Shield",keyguard!=null&&keyguard.isDeviceSecure()?"Screen lock configured":"Set a secure screen lock","Review lock settings",()->start(new Intent(Settings.ACTION_SECURITY_SETTINGS)));
        option("Settings","Android updates","Check for device and security releases",()->{
            if(!start(new Intent("android.settings.SYSTEM_UPDATE_SETTINGS")))start(new Intent(Settings.ACTION_SETTINGS));
        });
        option("Apps","Install unknown apps","Review which apps are allowed to install packages",()->start(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES)));
        option("Shield","Security settings","Review permissions and protection",()->start(new Intent(Settings.ACTION_SECURITY_SETTINGS)));
        gap(18);hint("The patch level is a date reported by Android. Your device maker determines which updates are available.");
    }
    void select(){
        try{
            startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("*/*").putExtra(Intent.EXTRA_LOCAL_ONLY,true).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION),PICK);
        }catch(ActivityNotFoundException e){note("No document picker available");}
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request==PICK&&result==RESULT_OK&&data!=null&&data.getData()!=null){
            android.net.Uri uri=data.getData();
            run("Scanning your selection",e->{Engine.Verdict r=e.document(uri);Refresh.record(this,r);return "File scan finished. See the local result below.";});
        }
    }
    void coverage(){
        screen("coverage",this::home);heading("Scan coverage","Shield","Guard",this::home);
        String report=status.getString("apps-result","");
        if(status.contains("apps-start")){
            add(label("App scan unfinished",22,fg,true));gap(8);
            int planned=status.getInt("apps-planned",0),completed=status.getInt("apps-progress",-1);
            if(planned>0&&completed>=0&&completed<=planned){
                hint(completed+" of "+planned+" app file checks saved for this scan.");gap(6);
            }
            hint("Started "+date(status.getLong("apps-start",0))+". An interrupted scan can resume from recent completed checks.");
            gap(18);
        }
        if(!report.isEmpty()){
            section("Last app result");hint(date(status.getLong("apps-check",0))+"  ·  Daily "+status.getInt("apps-feed",0));gap(10);
            TextView detail=label(report,15,fg,false);detail.setTextIsSelectable(true);add(detail);gap(15);
            if(Engine.coverageExpired(status)){
                hint("The scanner or definitions changed since this scan. Run another check.");gap(12);
            }
        }else{hint("No finished app checks on record.");gap(14);}
        hint("A partial result means some files could not be fully checked. Even when selected components pass, the whole package remains incomplete.");
        section("More thorough checks");
        hint("Connect power. Guard can reuse completed checks from the last 12 hours if the app and definitions are unchanged. These manual scans can take hours. Daily checks use standard limits.");
        gap(13);add(pill("Start extended scan",true,()->apps(ScanMode.EXTENDED)));gap(9);
        hint("Up to 512 MiB per file, 768 MiB expanded and four minutes per APK.");
        gap(13);add(pill("Review larger apps",false,this::largeReview));gap(9);
        hint("For oversized files or timeouts. Review the higher limits before starting.");
        gap(16);add(pill("Back to Guard",false,this::home));
    }
    void largeReview(){
        screen("large",this::coverage);heading("Large app review","Shield","Coverage",this::coverage);
        section("On power only");
        hint("This optional check can use a lot of memory. It allows up to 1 GiB per APK, 3 GiB of total scan data, 30,000 entries and 30 minutes per APK before a separate component check.");
        gap(14);hint("Connect power, free at least 3 GiB of memory and keep 6 GiB of storage free. Guard checks for heat where supported and watches power and resources during the scan.");
        section("Up to three hours");
        hint("The scan budget counts both the APK and the contents the scanner unpacks. Keep Guard open. You can stop from the main screen. If interrupted, start again to reuse recent completed checks. This cannot access hidden apps or private app data. A partial result still needs review.");
        gap(18);add(pill("Start large app review",true,()->apps(ScanMode.LARGE)));
        gap(10);add(pill("Back to coverage",false,this::coverage));
    }
    void verifyOriginals(){
        run("Checking original app files",e->{
            try{return ProductIntegrity.check(e,s->progress(e,s)).summary();}
            catch(InterruptedException stopped){throw stopped;}
            catch(Exception unavailable){return "OS integrity check incomplete. Check the original image and try again.";}
        });
    }
    void apps(){apps(ScanMode.STANDARD);}
    void apps(ScanMode mode){
        run("Preparing app scan",e->{
            Engine.Verdict r=e.apps(false,mode,s->progress(e,s));Refresh.recordApps(this,r);
            if(!e.pauseReason.isEmpty())return "Paused. "+e.pauseReason+" Progress saved in Scan coverage.";
            if(r.unreadable>0)return "Partial scan saved. Open Scan coverage to review what remains.";
            return "App scan finished. Open Scan coverage for the result.";
        });
    }
    void about(){
        screen("about",this::settings);heading("About protection","Shield","Guard",this::home);
        add(label("nu_ Guard",33,fg,true));gap(10);hint("0.3.12  ·  Android 17");
        section("Scope");
        hint("Checks selected files, visible installed apps, nu_ preloads and updated system apps. Guard itself, the Android base, apps without a visible launcher, other profiles and private app data stay outside this scan. A clean result covers only the files and components examined.");
        gap(15);hint("Recent completed checks resume for 12 hours or until definitions or app files change. Standard limit 256 MiB per file and 512 MiB expanded. Standard scans allow 100 seconds for a document or 110 seconds for an app package. Extended scans allow up to 512 MiB per package, 768 MiB expanded and four minutes per package. Large app reviews allow 1 GiB, 3 GiB of total scan data and 30 minutes. Both manual checks need power and stop after three hours. If a package is too large or a scan is incomplete, Guard may inspect selected code and manifest entries in packages up to 2 GiB. These results remain partial. Encrypted archives and exceeded limits need review. No automatic deletion or quarantine.");
        section("Updates and privacy");
        hint("FreshClam contacts ClamAV for definitions. The engine updater verifies signed Termux metadata and tests compatible engine libraries before switching. Each check can use mobile data. Your files, app list and scan results are not uploaded. The latest result, unreviewed finding, update dates and hashed scan progress stay in private storage. A matching, signed nu_ Home can read one status code for its shield. Your system and Play Protect use their own settings.");
        gap(15);hint("ClamAV 1.5.5, GPL version 2. Android builds from the signed Termux repository. nu_ Guard uses ClamAV as a separate program. Source, licence notices and build instructions accompany the APK.");
    }
}
