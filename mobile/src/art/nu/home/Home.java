// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.app.role.RoleManager;
import android.content.*;
import android.content.pm.*;
import android.content.res.Configuration;
import android.graphics.*;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.text.TextUtils;
import android.text.format.DateFormat;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
import static android.view.Gravity.*;

public final class Home extends Ui {
    static final String GUARD="art.nu.guard",MONO="com.mono.messenger",SHAM="studio.shamwui.mobile",OMNI="com.omni.circle";
    static final String VOLT="art.nu.yolk",GLOBE="art.nu.globe",SYNTH="art.nu.shamwui",OIDAR="art.nu.oidar";
    static final String FILES="art.nu.files",CREATE="art.nu.create",FIREFOX="org.mozilla.firefox",PORTAL="art.nu.portal";
    static final String FIREFOX_CERT="a78b62a5165b4494b2fead9e76a280d22d937fee6251aece599446b2ea319b04";
    final ExecutorService executor=Executors.newSingleThreadExecutor();
    final ExecutorService packages=Executors.newSingleThreadExecutor();
    final List<String> history=new ArrayList<>();
    Library library;
    final AppOptions options=new AppOptions(this);
    Lab studio;
    Pages pages;
    Auku auku;
    Future<?> current;
    String last="";
    int guardState=-1;
    TextView shieldNote;
    LinearLayout guardLink;
    boolean ownGuard(){
        return getPackageManager().checkSignatures(getPackageName(),GUARD)==PackageManager.SIGNATURE_MATCH;
    }
    void guardSummary(){
        if(shieldNote==null||!page.equals("home"))return;
        int token=generation;
        packages.execute(()->{
            int code=-1;
            try{
                PackageManager pm=getPackageManager();
                ProviderInfo provider=pm.resolveContentProvider("art.nu.guard.status.v1",0);
                if(provider!=null&&GUARD.equals(provider.packageName)&&ownGuard()){
                    Bundle result=getContentResolver().call(Uri.parse("content://art.nu.guard.status.v1"),"summary",null,null);
                    if(result!=null)code=result.getInt("state",-1);
                }
            }catch(RuntimeException ignored){}
            final int state=(code>=0&&code<=4)?code:-1;
            main.post(()->{
                if(generation!=token||isDestroyed()||shieldNote==null)return;
                guardState=state;
                String[] words={"","Update","Paused","Review","Partial"};
                String[] meanings={"Engine and definitions current","Check updates","Updates paused","Review a detection","Scan incomplete"};
                String title=state<0?"Check":words[state];
                shieldNote.setText(width()<355&&state!=0?"!":title);
                shieldNote.setVisibility(title.isEmpty()?View.GONE:View.VISIBLE);
                guardLink.setTooltipText(state<0?"Open Guard to check":meanings[state]);
                if(Build.VERSION.SDK_INT>=30)guardLink.setStateDescription(state<0?"Check protection":meanings[state]);
            });
        });
    }
    boolean settingsOpened;
    boolean paused;
    int screenHeight,screenWidth;
    Runnable afterSave;
    byte[] exportData;
    String exportName;
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        library=new Library(this);
        auku=new Auku(this);
        studio=new Lab(this);pages=new Pages(this);
        if(b!=null){
            studio.restore(b);

        }
        enter(getIntent());
    }
    void enter(Intent i){
        String a=i==null?"":i.getAction();
        if(Intent.ACTION_ASSIST.equals(a))auku.open(false);
        else if(Playback.SHOW.equals(a))auku.music.show();
        else home();
    }
    @Override protected void onNewIntent(Intent i){
        super.onNewIntent(i);
        setIntent(new Intent(i.getAction()));
        enter(i);
    }
    @Override protected void onSaveInstanceState(Bundle b){
        super.onSaveInstanceState(b);
        studio.saveState(b);
        // Keep conversations and unsent drafts out of the system state bundle.
    }
    @Override public void onConfigurationChanged(Configuration c){
        options.close();
        super.onConfigurationChanged(c);
        if("home".equals(page))mount();
        else if("games".equals(page)||"apps".equals(page))library.open("games".equals(page),library.term,library.projects);
        else if(body!=null){
            int s=Math.max(width()<350?17:24,(width()-588)/2);
            pad(body,s,10,s,20);
        }
    }
    @Override protected void onResume(){
        super.onResume();paused=false;
        options.returned();
        if("news".equals(page)&&auku.news.active==null)auku.news.show(false);
        if(("askingPeer".equals(page)&&auku.peers.inFlight==null)||("peers".equals(page)&&auku.peers.api&&auku.peers.secretField==null))auku.peers.open();
        if("switch".equals(page) && settingsOpened){settingsOpened=false;switcher();}
        if("home".equals(page)&&(screenHeight!=height()||screenWidth!=width()))mount();
        else{guardSummary();if("home".equals(page))pages.refresh();}
    }
    @Override protected void onPause(){paused=true;if(auku!=null){auku.voice.pause();auku.routines.run.pause();}super.onPause();}
    @Override public void onWindowFocusChanged(boolean hasFocus){
        super.onWindowFocusChanged(hasFocus);
        if(auku!=null&&hasFocus)auku.routines.run.focus();
    }
    @Override public void onRequestPermissionsResult(int code,String[] names,int[] results){
        super.onRequestPermissionsResult(code,names,results);
        if(code==VoicePad.REQUEST&&auku!=null)auku.voice.permissionResult();
    }
    @Override protected void onStop(){
        super.onStop();
        if(auku!=null)auku.stop(false);
    }
    @Override public void onTrimMemory(int level){
        super.onTrimMemory(level);
        if(level>=android.content.ComponentCallbacks2.TRIM_MEMORY_UI_HIDDEN&&paused)LocalEar.releaseMemory();
    }
    @Override protected void onDestroy(){
        options.close();
        if(auku!=null){auku.stop(false);auku.voice.destroy();auku.desk.destroy();auku.quick.shutdownNow();}
        generation++;
        executor.shutdownNow();packages.shutdownNow();
        main.removeCallbacksAndMessages(null);super.onDestroy();
    }
    @Override void beforePage(){
        options.close();
        if(auku!=null)auku.routines.run.detach();
        if(pages!=null)pages.detach();
        if(current!=null){current.cancel(true);current=null;}
        if(auku!=null)auku.stop(false);
        settingsOpened=false;
    }
    @Override void back(){
        if(auku!=null&&auku.voice.turn!=null){auku.voice.cancel();return;}
        if(page.equals("home")){
            if(pages.index!=0){pages.go(0,false);return;}
            if(!isHome())moveTaskToBack(true);
            return;
        }
        super.back();
    }
    <T> void work(Callable<T> job,java.util.function.Consumer<T> ok,java.util.function.Consumer<String> fail){
        int token=generation;
        if(current!=null)current.cancel(true);
        current=executor.submit(()->{
            try{
                T result=job.call();
                if(!Thread.currentThread().isInterrupted())main.post(()->{if(generation==token&&!isDestroyed())ok.accept(result);});
            }catch(Exception|AssertionError x){
                String s=x.getMessage();
                final String message=s==null?"Could not complete the request":s;
                if(!Thread.currentThread().isInterrupted())main.post(()->{if(generation==token&&!isDestroyed())fail.accept(message);});
            }
        });
    }
    static String read(InputStream raw,int limit) throws IOException {
        try(InputStream in=raw; ByteArrayOutputStream out=new ByteArrayOutputStream()){
            int k;byte[] b=new byte[16384];
            while((k=in.read(b))!=-1){
                if(out.size()+k>limit)throw new IOException("File too large");
                out.write(b,0,k);
            }
            return out.toString("UTF-8");
        }
    }
    boolean signedBrowser(){
        if(Build.VERSION.SDK_INT<28)return false;
        try{
            PackageManager pm=getPackageManager();
            byte[] fingerprint=new byte[32];
            for(int i=0;i<32;i++)fingerprint[i]=(byte)Integer.parseInt(FIREFOX_CERT.substring(i*2,i*2+2),16);
            return pm.hasSigningCertificate(FIREFOX,fingerprint,PackageManager.CERT_INPUT_SHA256)&&pm.getLaunchIntentForPackage(FIREFOX)!=null;
        }catch(RuntimeException e){return false;}
    }
    boolean genuineTool(String id){
        if(FIREFOX.equals(id))return signedBrowser();
        if(FILES.equals(id)||CREATE.equals(id)||PORTAL.equals(id))return installedEdition(id);
        return true;
    }
    void launch(String id,String label){
        if(!genuineTool(id)){note("Install the matching signed copy of "+label+" first.");return;}
        if(id.equals(GUARD)&&!ownGuard()){note("Check the signature of nu_ Guard");return;}
        Intent i=getPackageManager().getLaunchIntentForPackage(id);
        if(i==null||!start(i))note(label+" is not available on this device");
    }
    boolean installedEdition(String pkg){
        try{return getPackageManager().checkSignatures(getPackageName(),pkg)==PackageManager.SIGNATURE_MATCH&&getPackageManager().getLaunchIntentForPackage(pkg)!=null;}
        catch(RuntimeException e){return false;}
    }
    void edition(String id){
        if(installedEdition(id)){launch(id,"nu_ app");return;}
        if(OIDAR.equals(id)){note("Install the signed Oidar app from the nu_ OS kit.");return;}
        if(SYNTH.equals(id))launch(SHAM,"Shamwui");
        else if(VOLT.equals(id))launch("art.rv48.yolkvolt","Yolk Volt");
        else if(GLOBE.equals(id))launch("com.paradiseglobe.game","Paradise Globe");
    }
    List<Object> desktopTools() throws Exception{
        Nu compiler=new Nu(getAssets().open("tokens.txt"));
        List<Object> rows=compiler.run(compiler.compile(read(getAssets().open("Apps.nu"),8192)));
        if(rows.size()!=16)throw new IOException("Incomplete app list");
        return rows;
    }
    void addTools(){
        section("Tools");
        try{
            List<Object> rows=desktopTools();
            for(int j=0;j<rows.size();j+=4){
                String key=(String)rows.get(j),symbol=(String)rows.get(j+1),label=(String)rows.get(j+2);
                String id=key.equals("files")?FILES:key.equals("create")?CREATE:key.equals("firefox")?FIREFOX:key.equals("portal")?PORTAL:null;
                if(id==null)throw new IOException("Unknown app");
                option(symbol,label,genuineTool(id)?(String)rows.get(j+3):"Install the signed app from your kit",()->launch(id,label));
            }
        }catch(Exception e){hint("Open All apps to find installed tools.");}
    }
    void editions(){
        screen("editions",this::home);heading("nu_ apps");
        gap(10);add(label("Made with nu_",29,fg,true));gap(8);
        hint("The Home shortcuts use these editions when installed. Other versions remain in All apps.");gap(24);
        option("Volt","Yolk Volt",installedEdition(VOLT)?"nu_ edition  ·  Swim and survive":"Open original",()->edition(VOLT));
        option("Globe","Paradise Globe",installedEdition(GLOBE)?"nu_ edition  ·  Grow a settlement":"Open original",()->edition(GLOBE));
        option("Shamwui","Shamwui",installedEdition(SYNTH)?"nu_ edition  ·  Make a track":"Open original",()->edition(SYNTH));
        option("Shamwui","Oidar",installedEdition(OIDAR)?"Music, live radio, podcasts and TV":"Get Oidar from the nu_ OS kit",()->edition(OIDAR));
        addTools();
        section("More");
        option("Games","Games","Find the other editions",()->library.open(true,""));
        option("Studio","nu_ Studio","Write a program in text or symbols",studio::open);
    }
    void settings(String action){
        settingsOpened=true;
        if(!start(new Intent(action))&&!start(new Intent(Settings.ACTION_SETTINGS))){
            note("Android settings are unavailable");
            settingsOpened=false;
        }
    }
    String currentHome(){
        ResolveInfo r=getPackageManager().resolveActivity(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME),PackageManager.MATCH_DEFAULT_ONLY);
        return (r==null||r.activityInfo==null)?"":r.activityInfo.packageName;
    }
    boolean isHome(){return getPackageName().equals(currentHome());}
    String appLabel(String pkg,String fallback){
        try{return Library.clean(getPackageManager().getApplicationLabel(getPackageManager().getApplicationInfo(pkg,0)));}
        catch(Exception e){return fallback;}
    }
    String homeLabel(){
        String pkg=currentHome();
        if(pkg.isEmpty()||pkg.equals("android"))return "Ask each time";
        try{return getPackageManager().getApplicationLabel(getPackageManager().getApplicationInfo(pkg,0)).toString();}
        catch(Exception e){return pkg;}
    }
    boolean assistantHere(){
        if(Build.VERSION.SDK_INT>=29){
            RoleManager m=getSystemService(RoleManager.class);
            if(m!=null && m.isRoleAvailable(RoleManager.ROLE_ASSISTANT))return m.isRoleHeld(RoleManager.ROLE_ASSISTANT);
        }
        return false;
    }
    void role(boolean assistant){
        settingsOpened=true;
        if(assistant){
            // ASSISTANT is not directly requestable on stock Android 15.
            // Android's picker always owns consent, including when switching back.
            if(!start(new Intent(Settings.ACTION_VOICE_INPUT_SETTINGS))){
                settings(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS);
            }
            return;
        }
        if(Build.VERSION.SDK_INT>=29){
            RoleManager m=getSystemService(RoleManager.class);
            String key=RoleManager.ROLE_HOME;
            if(m!=null&&m.isRoleAvailable(key)&&!m.isRoleHeld(key)){
                try{startActivityForResult(m.createRequestRoleIntent(key),81);return;}
                catch(ActivityNotFoundException|SecurityException ignored){}
            }
        }
        settings(Settings.ACTION_HOME_SETTINGS);
    }
    void home(){pages.index=0;pages.focus="";pages.wanted="";mount();}
    void mount(){
        screen("home",null);
        screenWidth=width();screenHeight=height();
        boolean shorty=height()<760;
        boolean narrow=width()<360;
        pad(body,side,7,side,10);
        LinearLayout head=row();
        TextView logo=label("nu_",31,fg,false);
        logo.setTypeface(Typeface.create(regular,Typeface.BOLD));
        logo.setLetterSpacing(-.058f);
        head.addView(logo,lp(AUTO,49));
        spacer(head);
        shieldNote=null;guardLink=null;guardState=-1;
        if(getPackageManager().getLaunchIntentForPackage(GUARD)!=null&&ownGuard()){
            guardLink=row();pad(guardLink,9,0);
            guardLink.addView(glyph("Shield",23,accent),lp(30,48));
            shieldNote=label("",12,fg,true);pad(shieldNote,4,0,6,0);
            shieldNote.setVisibility(View.GONE);
            guardLink.addView(shieldNote,lp(AUTO,48));
            button(guardLink,"nu_ Guard",panel,26,line,()->launch(GUARD,"nu_ Guard"));
            head.addView(guardLink,lp(AUTO,48));space(head,8);
            guardSummary();
        }
        TextView sw=label("Switch",14,fg,true);pad(sw,8,7);
        LinearLayout swap=row();pad(swap,9,0,13,0);
        swap.addView(sw,lp(AUTO,48));swap.addView(glyph("Switch",21,accent),lp(24,48));
        button(swap,"Switch Home",panel,31,line,this::switcher);
        head.addView(swap,lp(AUTO,48));add(head);
        LinearLayout front=col();
        space(front,shorty?5:12);
        TextClock clock=new TextClock(this);
        clock.setFormat24Hour("HH:mm");clock.setFormat12Hour("h:mm");
        clock.setTextSize(narrow?62:shorty?70:82);clock.setLetterSpacing(-.055f);
        clock.setTypeface(regular);clock.setGravity(CENTER);clock.setTextColor(fg);
        clock.setIncludeFontPadding(false);add(front,clock);
        TextClock date=new TextClock(this);
        date.setFormat24Hour("EEEE, d MMMM");date.setFormat12Hour("EEEE, d MMMM  ·  a");
        date.setTypeface(regular);date.setTextColor(sub);date.setGravity(CENTER);date.setTextSize(15);
        date.setIncludeFontPadding(false);date.setLetterSpacing(.035f);add(front,date);
        // A blank, unbranded Home surface is available for user shortcuts.
        FrameLayout hero=new FrameLayout(this);hero.setBackgroundColor(bg);
        hero.setMinimumHeight(dp(108));
        hero.setContentDescription("Home shortcuts");
        hero.setOnLongClickListener(v->{pages.homeEditor();return true;});
        pages.homeArea=hero;
        LinearLayout.LayoutParams fill=lp(ALL,0);fill.weight=1;
        fill.leftMargin=fill.rightMargin=0;
        front.addView(hero,fill);pages.attach(front);
        LinearLayout ask=row();pad(ask,20,0,11,0);
        ask.addView(glyph("auku_",27,bg),lp(31,60));space(ask,11);
        LinearLayout words=col();
        add(words,label("Ask auku_",18,bg,true));space(words,1);
        add(words,label("Hold to speak",12,bg,false));grow(ask,words);
        ask.addView(glyph("Mic",24,bg),lp(43,54));
        button(ask,"Ask auku_",accent,36,0,()->auku.open(true));
        auku.voice.attach(ask);
        LinearLayout search=row();grow(search,ask);space(search,10);
        View web=glyph("Globe",26,accent);
        button(web,"Search the web with auku_",panel,32,line,()->auku.web.show(true));
        web.setTooltipText("Web search");search.addView(web,lp(60,60));add(search);
        gap(shorty?13:19);
        LinearLayout dock=row();
        shortcut(dock,"Mono","Mono Messenger",()->launch(MONO,"Mono Messenger"));
        shortcut(dock,"Shamwui","Shamwui",()->edition(SYNTH));
        shortcut(dock,"Studio","nu_ Studio",studio::open);
        shortcut(dock,"Games","Games",()->library.open(true,""));
        add(dock);gap(shorty?9:15);
        rule(body);gap(6);
        LinearLayout nav=row();
        nav.addView(icon("Sun","Appearance",this::appearance),lp(48,48));
        spacer(nav);
        LinearLayout drawer=row();pad(drawer,12,0);
        drawer.addView(glyph("Apps",21,accent),lp(25,49));space(drawer,8);drawer.addView(label("All apps",15,fg,true),lp(AUTO,49));
        button(drawer,"All apps",bg,26,0,()->library.open(false,""));
        nav.addView(drawer,lp(AUTO,49));spacer(nav);
        nav.addView(icon("Settings","Home settings",this::preferences),lp(48,48));add(nav);
    }
    void shortcut(LinearLayout dock,String name,String description,Runnable run){
        LinearLayout cell=col();cell.setGravity(CENTER);
        int size=width()<360?50:58;
        View icon=glyph(name,28,accent);icon.setBackground(shape(panel,20,line));
        String app=name.equals("Mono")?MONO:name.equals("Shamwui")?(installedEdition(SYNTH)?SYNTH:SHAM):null;
        cell.addView(library.dock(app,icon),lp(size,size));space(cell,9);
        TextView label=label(name,width()<360?12:13,fg,true);
        label.setGravity(CENTER);cell.addView(label,lp(ALL,AUTO));
        button(cell,description,Color.TRANSPARENT,18,0,run);
        options.bind(cell,app);grow(dock,cell);
    }
    void switcher(){
        screen("switch",this::home);heading("Switch Home");
        boolean here=isHome();
        add(tag("Current Android Home"));gap(7);add(label(homeLabel(),34,fg,true));gap(12);
        hint("Choose which Home opens when you swipe up or press the Home button. Android keeps your apps and their data.");
        gap(18);add(pill(here?"Choose another Home":"Use nu_ Home",true,()->role(false)));
        gap(10);add(pill("Android Home picker",false,()->settings(Settings.ACTION_HOME_SETTINGS)));
        section("Assistant");
        boolean chosen=assistantHere();
        option("auku_",chosen?"auku_ is selected":"Use auku_ as assistant",
            chosen?"Review the Android assistant setting":"Choose nu_ Home under Default digital assistant app",()->role(true));
        section("Open once");
        if(getPackageManager().getLaunchIntentForPackage(OMNI)!=null){
            option("Switch",appLabel(OMNI,"Omni Circle"),"Your other Home app",()->launch(OMNI,"Omni Circle"));
        }
        // Expose the device launcher only when Android resolves an exported, built-in Home.
        Intent homes=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME);
        Set<String> offered=new HashSet<>();
        for(ResolveInfo r:getPackageManager().queryIntentActivities(homes,PackageManager.MATCH_DEFAULT_ONLY)){
            ActivityInfo info=r.activityInfo;
            if(info==null||!info.exported||(info.applicationInfo.flags&ApplicationInfo.FLAG_SYSTEM)==0)continue;
            String id=info.packageName;
            if(id.equals(getPackageName())||id.equals(OMNI)||id.equals("android")||id.equals("com.android.settings")||!offered.add(id))continue;
            ComponentName name=new ComponentName(id,info.name);
            option("Home",appLabel(id,"Device launcher"),"Open the built-in Home",()->{
                if(!start(new Intent(homes).setComponent(name).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)))settings(Settings.ACTION_HOME_SETTINGS);
            });
        }
        option("auku_","nu_ Home","Return to auku_",this::home);
        option("Settings","Default apps","Choose Home, assistant or SMS app in Android",()->settings(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS));
        gap(14);hint("Switching Home keeps Android, the existing firmware and your files in place.");
    }
    void preferences(){
        screen("settings",this::home);heading("Home settings");
        option("Switch","Switch Home",homeLabel()+" is selected",this::switcher);
        option("Home","Home shortcuts","Choose apps for your first screen",pages::homeEditor);
        option("Apps","App pages","Move apps, add folders and name pages",pages::overview);
        option("Sun","Appearance","Background, text and UI colour",this::appearance);
        option("auku_","auku_","On-device answers and web search",()->auku.open(false));
        option("Learn","Learning and code","Ratings, saved answers and nu_ programs",auku.profile::show);
        option("Mic","Voice & search","Speech provider, replies and web access",auku::preferences);
        option("Apps","nu_ apps","Games, Oidar, Files, Create and Firefox",this::editions);
        option("Mono","Mono Messenger","Open messages in Mono",()->launch(MONO,"Mono Messenger"));
        option("Shamwui","Shamwui","Open the synth and sampler",()->edition(SYNTH));
        option("Shield","nu_ Guard","Antivirus, local scans and updates",()->launch(GUARD,"nu_ Guard"));
        option("Check","Run checks","Language, classifier and integration",this::health);
        option("Settings","Android settings","System preferences",()->settings(Settings.ACTION_SETTINGS));
        option("Info","About nu_ Home","Version 0.4.4  ·  Personal edition",this::about);
    }
    void appearance(){
        screen("appearance",this::home);heading("Appearance");
        TextView a=label("nu_ Home",32,fg,true);add(a);gap(6);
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
        item.addView(glyph("auku_",27,accent),lp(32,32));space(item,12);
        grow(item,label("Ask auku_",18,fg,true));
        item.addView(glyph("Arrow",20,accent),lp(28,32));
        item.setBackground(shape(panel,18,line));add(item);gap(22);
        pair("Reset",()->{
            prefs.edit().remove("paper").remove("text.day").remove("text.night").remove("ui.day").remove("ui.night").apply();
            colors();appearance();
        },"Done",this::home);
        gap(17);hint("Appearance applies to nu_ Home and its built-in tools. Other apps use their own settings.");
    }
    void paper(boolean value){prefs.edit().putBoolean("paper",value).apply();colors();appearance();}
    void health(){
        screen("health",this::preferences);heading("Run checks");
        hint("Checks run locally. No apps are opened. Your defaults stay the same.");
        section("Android");
        for(String[] pair:new String[][]{{"Mono Messenger",MONO},{"Shamwui original",SHAM},{"nu_ Shamwui",SYNTH},{"Oidar",OIDAR},{"nu_ Files",FILES},{"nu_ Create",CREATE},{"Firefox",FIREFOX},{"nu_ Portal",PORTAL},{"nu_ Yolk Volt",VOLT},{"nu_ Paradise Globe",GLOBE},{appLabel(OMNI,"Omni Circle"),OMNI},{"nu_ Guard",GUARD}}){
            LinearLayout row=row();grow(row,label(pair[0],16,fg,true));
            boolean found=genuineTool(pair[1])&&getPackageManager().getLaunchIntentForPackage(pair[1])!=null&&(!GUARD.equals(pair[1])||ownGuard())&&(!pair[1].startsWith("art.nu.")||installedEdition(pair[1]));
            row.addView(label(found?"Available":"Missing",14,sub,false),lp(AUTO,42));add(row);
        }
        section("nu_ compiler");TextView status=result("Checking examples…");
        work(()->studio.check(),status::setText,why->status.setText("Check failed\n"+why));
        gap(18);add(pill("Run again",false,this::health));
    }
    void about(){
        screen("about",this::preferences);heading("About");
        add(label("nu_ Home",35,fg,true));gap(7);add(tag("0.4.4   /   Android"));gap(15);
        hint("auku_’s nu_ programs run on this device. Qwen3-0.6B Q8_0 and llama.cpp generate local chat replies. Chat history stays in memory. Learning stores your ratings as numbers. Answers you teach and code you apply stay in private app storage. Web search sends a query to the providers you choose. Quick answers are opt-in. System speech and other apps may send data online. They can see your IP address. Opening a result leaves auku_. New conversation clears both views. Generated answers can be wrong.");
        gap(13);hint("Offline English uses Vosk with the small US English model. Voice input is active for a single request. auku_ keeps no audio files. Use Voice & search to change speech services.");
        gap(13);hint("The shield reads a status code from a matching signed copy of nu_ Guard. It cannot read your scan details. Tap the shield to review protection.");
        gap(13);hint("Mono and Shamwui are independent apps. Messages are composed and sent inside Mono. Its privacy settings apply there.");
        gap(13);hint("Studio runs nu_ bytecode locally with limits. Saved tools and the page layout use app storage. Export uses Android’s document picker.");
        section("Licences");
        option("Info","Qwen3-0.6B","Apache 2.0",()->license("Qwen3","Qwen-LICENSE.txt"));
        option("Info","Vosk and English model","Alpha Cephei · Apache 2.0",()->license("Vosk","Qwen-LICENSE.txt"));
        option("Info","llama.cpp","MIT",()->license("llama.cpp","llama-LICENSE.txt"));
        option("Info","nu_ Home integration","GPL version 3 or later",()->license("GPL","GPL.txt"));
        gap(18);hint("nu_ language assets and lettering are included for personal testing. Review the project notices before sharing.");
    }
    void license(String name,String file){
        screen("license",this::about);heading(name);
        try{add(label(read(getAssets().open(file),150000),13,fg,false));}catch(IOException e){hint("See the source package for this licence.");}
    }
    void export(String file,byte[] content){
        Intent intent=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType(file.endsWith(".nu")?"text/plain":"application/octet-stream").putExtra(Intent.EXTRA_TITLE,file);
        exportName=file;exportData=content.clone();
        try{startActivityForResult(intent,91);}
        catch(ActivityNotFoundException|SecurityException e){exportData=null;note("Android document picker unavailable");}
    }
    @Override protected void onActivityResult(int request,int code,Intent data){
        super.onActivityResult(request,code,data);
        if(request==PhoneActions.OIDAR_RESULT){auku.routines.run.playerResult(code==RESULT_OK);return;}
        if(request==Coder.PICK){if(code==RESULT_OK)auku.coder.picked(data);return;}
        if(request==Music.PICK){if(code==RESULT_OK)auku.music.picked(data);return;}
        if(request==Desk.PICK){if(code==RESULT_OK)auku.desk.picked(data);return;}
        if(request==91){
            byte[] output=exportData;exportData=null;
            if(code==RESULT_OK&&data!=null&&data.getData()!=null&&output!=null){
                Uri uri=data.getData();
                if(!ContentResolver.SCHEME_CONTENT.equals(uri.getScheme())){note("Select a document provider");return;}
                work(()->{
                    try(OutputStream stream=getContentResolver().openOutputStream(uri,"wt")){
                        if(stream==null)throw new IOException();
                        stream.write(output);
                    }
                    return "Exported "+exportName;
                },this::note,error->note("Export failed"));
            }
        }
    }
}
