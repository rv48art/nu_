// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.content.pm.*;
import android.os.*;
import android.provider.AlarmClock;
import android.view.*;
import android.widget.*;
import java.util.*;

final class RoutineCases {
    final Smoke t;
    final Home h;
    final Routines studio;
    final RoutinePlan p;
    RoutineCases(Smoke test){
        t=test;h=t.h;studio=h.auku.routines;p=studio.engine();
    }
    void check(boolean yes,String x){t.require(yes,x);}
    void preview()throws Exception{
        t.until(()->"routinePreview".equals(h.page)&&studio.program!=null&&studio.checked.size()==studio.program.steps.size(),30,"Dry run");
    }
    void ask(String request){
        t.ui(()->{h.auku.open(false);h.auku.submit(request);});
    }
    void summary(String title){
        int count=0;StringBuilder missing=new StringBuilder();
        for(PhoneActions.Target target:studio.checked)if(target.ready)count++;else missing.append(" ").append(target.step.action.key);
        t.say("Dry run "+title+" · "+count+"/"+studio.checked.size()+" available"+(missing.length()>0?" · missing"+missing:""));
    }
    void dry()throws Exception{
        final String untouched=studio.data.getString("saved","[]"),notes=studio.data.getString("notes","[]");
        check(PhoneActions.hex("example").length()==64,"Stable labels");
        for(String[] row:new String[][]{
            {"timer 20 minutes",AlarmClock.ACTION_SET_TIMER},{"alarm 08:15",AlarmClock.ACTION_SET_ALARM},
            {"draft a text Hello",Intent.ACTION_SENDTO},{"draft an email Hello",Intent.ACTION_SENDTO},
            {"calendar event Test",Intent.ACTION_INSERT},{"share text Hello",Intent.ACTION_SEND},
            {"dial 5550101",Intent.ACTION_DIAL},{"navigate to Museum",Intent.ACTION_VIEW},
            {"search for the moon",Intent.ACTION_WEB_SEARCH},{"play Oidar",PhoneActions.PLAY}
        }){
            RoutinePlan.Step step=p.phrase(row[0],1);Intent intent=PhoneActions.external(step);
            check(intent.getAction().equals(row[1]),"Intent "+row[1]);
            check(!intent.getAction().equals(Intent.ACTION_CALL),"No direct calls");
            if(step.action.key.equals("timer"))check(intent.getIntExtra(AlarmClock.EXTRA_LENGTH,0)==1200,"Timer in seconds");
            if(step.action.key.equals("alarm"))check(intent.getIntExtra(AlarmClock.EXTRA_HOUR,-1)==8&&intent.getIntExtra(AlarmClock.EXTRA_MINUTES,-1)==15,"Exact time");
            if(row[1].equals(Intent.ACTION_SENDTO))check(intent.getData().getSchemeSpecificPart().isEmpty(),"No preselected recipient");
        }
        check(!PhoneActions.alertsEnabled(35,PackageManager.PERMISSION_DENIED),"Clock alerts checked");
        check(PhoneActions.alertsEnabled(32,PackageManager.PERMISSION_DENIED),"Earlier API behavior");
        check(PhoneActions.alertsEnabled(35,PackageManager.PERMISSION_GRANTED),"Clock alerts available");
        check(p.gate(true,false,true,false,0,1,"clock",true,true,0).equals("pause"),"Locked");
        check(p.gate(true,true,true,false,0,1,"handoff",true,false,0).equals("review"),"Review required");
        check(p.gate(true,true,true,false,0,1,"clock",true,true,901).equals("stop"),"Expired");
        check(p.gate(true,true,true,true,0,1,"open",true,true,1).equals("stop"),"Stopped");
        check(p.gate(true,true,false,false,0,1,"open",true,true,1).equals("preview"),"No approval");
        check(p.gate(true,true,true,false,0,1,"open",false,true,1).equals("unavailable"),"Missing");
        check(p.gate(true,true,true,false,1,1,"open",false,true,1).equals("done"),"End");
        ask("show my routines");t.checkPage("routines");
        if(studio.saved().isEmpty())t.snap("Routines");
        t.tap("Build a routine");t.checkPage("routineCompose");t.snap("BuildRoutine");
        ask("Build a routine called Focus time to play Oidar then start a twenty minute timer then open nu_ Guard");
        preview();summary("Focus time");
        check(studio.program.steps.size()==3&&studio.program.steps.get(1).arg.equals("1200"),"Duration and station");
        check(studio.checked.get(2).ready,"Installed Guard");
        check(t.is(()->studio.run.plan.isEmpty()&&!studio.run.active()),"No automatic run");
        t.snap("FocusRoutine");
        t.tap("Edit nu_ code");t.checkPage("routineCode");t.snap("RoutineCode");
        byte[] binary=studio.program.code;
        String text=studio.source;
        t.tap("Symbols");
        check(t.is(()->{
            View v=t.find(h.root,studio.source);
            if(!(v instanceof EditText)||h.studio.symbols==null)return false;
            EditText field=(EditText)v;
            if(field.getTypeface()!=h.studio.symbols)return false;
            for(int op:new int[]{0,1,11}){
                String mark=String.valueOf((char)(0xe000+op));
                if(!studio.source.contains(mark)||!field.getPaint().hasGlyph(mark))return false;
            }
            return true;
        }),"The routine editor renders halt, push and print in the bundled typeface");
        t.snap("RoutineSymbols");
        t.tap("Text");
        check(text.equals(studio.source),"Restore readable text after displaying symbols");
        t.tap("Symbols");t.tap("Test code");preview();
        check(Arrays.equals(binary,studio.program.code),"Symbols compile to identical code");
        ask("run Morning");preview();summary("Morning");t.snap("MorningRoutine");
        check(RoutineRun.variable(studio.program.steps.get(2)),"Unsaved destination");
        ask("run On my way");preview();summary("On my way");t.snap("ShareRoutine");
        check(RoutineRun.variable(studio.program.steps.get(0)),"Unsaved message");
        ask("build a routine to open ANameThatDoesNotExist7391 then share text Hello");preview();
        check(studio.reviewToken.isEmpty()&&t.is(()->!t.find(h.root,"Check the steps above").isEnabled()),"Missing app blocks execution");
        ask("build a routine to open Camera then send my files");t.checkPage("routineCompose");
        check(!studio.feedback.isEmpty()&&studio.program==null,"Unknown action rejected");
        ask("Build a routine to draft a text saying Hello");preview();
        check(studio.program.steps.get(0).action.key.equals("sms"),"Draft");
        check(studio.data.getString("saved","[]").equals(untouched)&&studio.data.getString("notes","[]").equals(notes),"No personal data written");
        check(!studio.run.active()&&studio.run.ledger.isEmpty(),"No execution");
        t.say("PASS  Compiled local text and symbols. App lookup only. No app launches, calls, sends, alarms, timers, saved routines or notes.");
    }
    void demo()throws Exception{
        check(!t.privateUi&&Build.HARDWARE.startsWith("ranchu"),"Dedicated emulator only");
        String before=studio.data.getString("saved",null),notes=studio.data.getString("notes",null);
        String pageBefore=h.prefs.getString(Pages.KEY,null);
        try{
            t.ui(()->{h.auku.open(false);h.hide();});SystemClock.sleep(900);
            t.tap("Routines");SystemClock.sleep(1300);t.tap("Build a routine");
            String query="Show time then save a note Check the mix then share text ?";
            t.ui(()->{
                ((EditText)t.find(h.root,"Name, for example Focus time")).setText("Mix review");
                ((EditText)t.find(h.root,"Play Oidar then start a 20 minute timer")).setText(query);
            });
            SystemClock.sleep(1500);t.tap("Build in nu_");preview();SystemClock.sleep(1200);
            t.tap("Edit nu_ code");SystemClock.sleep(1300);
            t.tap("Symbols");SystemClock.sleep(1200);t.tap("Test code");preview();
            t.ui(()->studio.save("Mix review"));
            String rid=studio.id;
            t.ui(()->h.pages.pinRoutine(rid));t.tap("Add to Home");
            t.until(()->h.pages.icons.containsKey("routine."+rid)&&h.pages.layout.home.contains("routine."+rid),30,"Saved shortcut offered");
            t.snap("RoutinePin");SystemClock.sleep(800);
            t.ui(()->h.pages.icons.get("routine."+rid).action.run());preview();
            check(!studio.run.active(),"Home shortcut only opens the preview");
            ask("run Mix review");preview();SystemClock.sleep(900);
            check(!studio.reviewToken.isEmpty(),"No missing actions");
            t.tap("Run routine");
            t.until(()->studio.run.at==2&&!studio.run.waiting&&studio.run.active(),20,"Stopped for choice");
            t.until(()->t.find(h.root,"Your message")!=null,8,"Variable review");
            t.snap("RoutineReview");SystemClock.sleep(1200);
            check(studio.readNotes().getJSONObject(0).getString("text").equals("Check the mix"),"Local note");
            t.tap("Stop");t.checkPage("routines");
            check(!studio.run.active(),"Stopped before chooser");
            t.ui(studio::notes);t.snap("RoutineNotes");SystemClock.sleep(1300);
            t.ui(()->studio.open(rid));preview();t.ui(()->studio.move(0,1));preview();
            check(studio.program.steps.get(0).action.key.equals("note"),"Move");
            t.ui(()->studio.apply(0,null));preview();
            check(studio.program.steps.size()==2,"Remove");
            t.say("PASS  Built, tested, saved, reopened by name, ran local steps, waited for private input, stopped before sharing, reordered and removed.");
        }finally{
            SharedPreferences.Editor e=studio.data.edit();
            if(before==null)e.remove("saved");else e.putString("saved",before);
            if(notes==null)e.remove("notes");else e.putString("notes",notes);
            e.commit();
            if(pageBefore==null)h.prefs.edit().remove(Pages.KEY).commit();else h.prefs.edit().putString(Pages.KEY,pageBefore).commit();
            t.ui(()->{studio.clear();h.home();});
        }
    }
    void music()throws Exception{
        check(!t.privateUi&&Build.HARDWARE.startsWith("ranchu"),"Dedicated emulator only");
        // Exercise only the signed music bridge. Do not send to Clock or messengers.
        ask("Build a routine called Focus to play Oidar then show time then share text ?");
        preview();summary("Music");check(!studio.reviewToken.isEmpty(),"Matching signed Oidar");
        SystemClock.sleep(1300);t.tap("Run routine");
        t.until(()->studio.run.at==2&&!studio.run.waiting&&studio.run.active(),40,"Oidar and clock display");
        check(studio.run.ledger.get(0).contains("started playback"),"Positive playback callback");
        t.snap("MusicHandoff");SystemClock.sleep(1600);t.tap("Stop");
        check(!studio.run.active(),"Stopped");
        t.say("PASS  auku_ → Oidar → verified playback position → local time → stopped before messaging.");
    }
    void model()throws Exception{
        check(!t.privateUi&&Build.HARDWARE.startsWith("ranchu"),"Dedicated emulator only");
        t.ui(()->{studio.create();studio.words="I want a twenty minute timer and then I want the Camera app. Please make those two steps.";studio.suggest();});
        t.until(()->studio.writer==null,240,"On-device model draft");
        t.snap("RoutineAI");
        check(studio.program==null&&!studio.run.active()&&!studio.modelDraft.isEmpty(),"Model proposes only");
        String sample=studio.modelDraft.replace("\n"," / ");
        t.say("Local model draft · "+sample.substring(0,Math.min(140,sample.length())));
        t.tap("Review suggestion");preview();
        check(studio.fromModel&&studio.program.steps.size()==2&&studio.program.steps.get(0).line().equals("timer 1200")&&studio.program.steps.get(1).line().equalsIgnoreCase("open Camera"),"Draft meaning");
        t.snap("RoutineAIReview");
        t.say("PASS  On-device suggestion converted to two nu_ steps only on review. No execution.");
    }
    void flow()throws Exception{
        check(!t.privateUi&&Build.HARDWARE.startsWith("ranchu")&&Build.VERSION.SDK_INT==35,"Isolated emulator only");
        // Use the emulator's own trusted system Clock and the signed Home and Guard pair.
        // Never set the user's alarm or change a personal device.
        t.ui(()->{h.auku.open(false);h.hide();});SystemClock.sleep(1300);
        String q="Build a routine called Focus to play Oidar then start a 12 second timer then open nu_ Guard";
        t.ui(()->{h.auku.composer.setText(q);});SystemClock.sleep(2000);t.ui(()->h.auku.submit(q));
        preview();summary("Clock and music");
        check(studio.program.steps.size()==3&&studio.checked.get(0).step.action.key.equals("oidar")&&
            studio.checked.get(1).step.line().equals("timer 12")&&studio.checked.get(2).step.line().equals("open nu_ Guard")&&h.ownGuard(),"Fixture plan");
        ComponentName target=studio.checked.get(1).intent.getComponent();
        check(target!=null&&(h.getPackageManager().getApplicationInfo(target.getPackageName(),0).flags&ApplicationInfo.FLAG_SYSTEM)!=0,"Known emulator clock");
        check(!studio.reviewToken.isEmpty(),"Signed apps present");
        t.snap("FocusPreview");SystemClock.sleep(1800);
        t.tap("Run routine");
        t.until(()->!studio.run.error.isEmpty()||studio.run.at==3,35,"Three steps handled");
        check(studio.run.at==3&&studio.run.ledger.size()==3&&studio.run.ledger.get(0).contains("started playback")&&studio.run.ledger.get(1).contains("Clock"),"Playback confirmed and Clock requested");
        t.until(()->h.paused,10,"Guard opened");SystemClock.sleep(2100);
        t.say("PASS  Signed Oidar played. A 12-second timer was requested from the emulator’s system Clock. Android accepted the Guard launch. No alarm or physical phone action.");
    }
    void headlines()throws Exception{
        check(!t.privateUi&&Build.HARDWARE.startsWith("ranchu"),"Isolated emulator only");
        t.ui(()->{h.auku.open(false);h.hide();});SystemClock.sleep(1350);
        String q="What’s in the news today?";
        t.ui(()->{h.auku.composer.setText(q);});SystemClock.sleep(1200);t.ui(()->h.auku.submit(q));
        t.until(()->h.page.equals("news")&&h.auku.news.active==null&&!h.auku.news.visible.isEmpty(),35,"Real headlines");
        SystemClock.sleep(2300);t.tap("Choose a section");SystemClock.sleep(1400);t.tap("Technology");
        t.until(()->h.page.equals("news")&&h.auku.news.active==null&&!h.auku.news.visible.isEmpty(),35,"Technology headlines");
        SystemClock.sleep(2100);t.ui(()->h.scroll.smoothScrollBy(0,h.dp(240)));SystemClock.sleep(1700);
        t.ui(()->h.auku.open(false));SystemClock.sleep(1200);
        t.tap("Other AI");SystemClock.sleep(1900);t.ui(()->h.auku.peers.clear());t.ui(()->h.auku.open(false));SystemClock.sleep(950);
        t.say("PASS  Live public headlines, section selection and optional provider screen. No external AI request.");
    }
    void run()throws Exception{
        t.until(()->h.auku.grammar.isDone(),30,"Grammar");
        switch(t.suite){
            case "routines":dry();break;
            case "routineflow":flow();break;
            case "newsfilm":headlines();break;
            case "routinetour":demo();break;
            case "routineai":model();break;
            case "routinemusic":music();break;
            default:throw new AssertionError();
        }
    }
}
