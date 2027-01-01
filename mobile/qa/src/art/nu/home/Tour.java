// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.view.*;
import android.view.accessibility.AccessibilityNodeInfo;
import java.io.*;
import java.util.*;

/** A deterministic screen demonstration for the disposable API 35 lab.
 * Supplies known, locally generated PCM instead of opening any microphone.
 * All recognizer output follows the installed app's ordinary command path. */
final class Tour {
    final Smoke t;
    final SpeechCases lab;
    final Home h;
    final Auku a;
    long start;
    Tour(SpeechCases s){lab=s;t=s.t;h=s.h;a=h.auku;}
    void mark(String message){
        t.say("Cue "+(SystemClock.elapsedRealtime()-start)+"   "+message);
    }
    void hold(int ms){SystemClock.sleep(ms);}
    void say(int i,int v)throws Exception{
        short[] samples=SpeechCases.wave(SpeechCases.NuSceneFixture.bytes(t.getContext().getAssets().open("spoken/phrase_"+v+"_"+i+".wav")));
        mark("Listening "+i);
        VoicePad.Turn turn=lab.listen(true);
        LocalEar engine=turn.ear;
        t.ui(turn::lowerMusic);
        LocalEar.CPU.execute(engine::decode);
        hold(590);
        mark("PCM "+v+" "+i);
        for(int at=0;at<samples.length;at+=1600){
            short[] packet=Arrays.copyOfRange(samples,at,Math.min(samples.length,at+1600));
            engine.input(packet,packet.length);Arrays.fill(packet,(short)0);hold(100);
        }
        t.ui(turn::finishInput);
        engine.end();mark("Released "+i);
        t.until(()->a.voice.turn==null,20,"voice result "+i);
        mark("Heard "+i);
    }
    Uri clip()throws Exception{
        t.require(h.installedEdition(Home.VOLT),"Install the signed game first");
        Context game=h.createPackageContext(Home.VOLT,0);
        Uri destination=MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);
        ContentValues meta=new ContentValues();
        meta.put(MediaStore.Audio.Media.DISPLAY_NAME,"Yolk Volt - Reef.ogg");
        meta.put(MediaStore.Audio.Media.MIME_TYPE,"audio/ogg");
        meta.put(MediaStore.Audio.Media.IS_PENDING,1);
        ContentResolver resolver=h.getContentResolver();
        Uri file=resolver.insert(destination,meta);
        t.require(file!=null,"Private playback fixture");
        try(InputStream in=game.getAssets().open("audio/menu.ogg");OutputStream out=resolver.openOutputStream(file,"w")){
            byte[] data=new byte[32768];int n;while((n=in.read(data))!=-1)out.write(data,0,n);
        }catch(Exception e){resolver.delete(file,null,null);throw e;}
        return file;
    }
    void checkDialog()throws Exception{
        t.getUiAutomation();
        t.ui(()->a.heard("open your vault",false,false));t.waitForIdleSync();hold(380);
        AccessibilityNodeInfo top=t.getUiAutomation().getRootInActiveWindow();
        t.require(top!=null&&!top.findAccessibilityNodeInfosByText("Yolk Volt").isEmpty(),"Check uncertain title first");
        t.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK);t.waitForIdleSync();
        t.require(t.is(()->a.draft.equals("open your vault")&&!h.paused),"Cancelled suggestion does not launch");
        t.ui(a::clear);
        t.ui(()->a.heard("open new apps",false,false));t.checkPage("editions");
        t.ui(h::home);
    }
    void run()throws Exception{
        if(t.suite.equals("aliases")){checkDialog();return;}
        t.require(h.checkSelfPermission("android.permission.RECORD_AUDIO")!=PackageManager.PERMISSION_GRANTED,"No mic access");
        boolean pref=h.prefs.contains("quick.web"),was=a.online(),read=h.prefs.contains("voice.reply"),reply=h.prefs.getBoolean("voice.reply",true);
        Uri music=clip();
        start=SystemClock.elapsedRealtime();
        try{
            t.ui(()->{h.prefs.edit().putBoolean("voice.reply",false).apply();a.online(true);a.web.scope=1;});
            mark("Home");hold(1650);
            lab.gesture();mark("Gesture");hold(910);
            t.ui(()->a.open(false));t.checkPage("auku");mark("Actions");hold(1840);
            say(12,0);
            t.waitForIdleSync();hold(380);
            AccessibilityNodeInfo prompt=t.getUiAutomation().getRootInActiveWindow();
            t.require(prompt!=null&&!prompt.findAccessibilityNodeInfosByText("Yolk Volt").isEmpty(),"Prompt for an uncertain game name");
            mark("Check spelling");hold(2140);t.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK);t.waitForIdleSync();
            t.ui(()->{a.clear();a.open(false);});hold(710);
            say(10,0);t.checkPage("music");
            t.require(t.is(()->t.find(h.root,"Speak to auku_")!=null),"Voice button in player");
            hold(1110);
            t.ui(()->a.music.picked(new Intent().setData(music)));
            t.until(()->Playback.active!=null&&Playback.active.playing&&Playback.active.position()>140,14,"In-app media");
            mark("Playing");hold(2520);
            say(2,0);
            t.until(()->Playback.active!=null&&!Playback.active.playing,15,"Voice pause");t.checkPage("music");
            hold(1020);t.require(t.is(()->!Playback.active.playing),"Resume race");
            mark("Paused");hold(1120);
            say(1,0);t.until(()->Playback.active!=null&&Playback.active.playing,10,"Voice play");t.checkPage("music");
            mark("Resumed");hold(1600);t.tap("Stop music");
            t.until(()->Playback.active==null,10,"Stopped");
            t.tap("Audio devices");t.checkPage("devices");mark("Devices");hold(2540);
            t.tap("Back");t.checkPage("auku");hold(740);
            say(8,0);
            t.until(()->h.page.equals("translate")&&a.desk.writer==null&&!a.desk.preparing&&!a.desk.translation.isEmpty(),20,"Voice translation");
            t.require(t.is(()->a.desk.translation.toLowerCase(Locale.ROOT).contains("buen")),"Spanish translation");
            mark("Translation");hold(2950);
            t.ui(()->{a.clear();a.open(false);});hold(710);
            t.ui(()->a.submit("summarize "+AssistantCases.STORY));
            t.until(()->h.page.equals("digest")&&!a.desk.excerpts.isEmpty(),30,"Source sentences");
            mark("Summary");hold(2550);
            t.ui(()->a.desk.context(a.desk.excerpts.get(0)));t.checkPage("excerpt");
            mark("Context");hold(2410);
            t.ui(()->{a.clear();a.open(false);a.web.scope=1;});hold(810);
            say(7,0);
            t.until(()->h.page.equals("web")&&a.web.search==null&&!a.web.summary.isEmpty(),30,"Live answer");
            mark("Source");hold(3200);
            t.ui(()->{a.clear();a.open(false);});hold(880);
            t.require(t.is(h::ownGuard),"Verified Guard");
            say(9,0);
            t.until(()->h.paused,16,"Opened app");
            hold(1100);
            AccessibilityNodeInfo root=t.getUiAutomation().getRootInActiveWindow();
            t.require(root!=null&&Home.GUARD.contentEquals(root.getPackageName()),"Guard actually in front");
            mark("Guard");hold(2800);
            t.require(h.checkSelfPermission("android.permission.RECORD_AUDIO")!=PackageManager.PERMISSION_GRANTED,"Mic remained off");
            mark("Complete");
        }finally{
            t.ui(()->{
                if(Playback.active!=null)Playback.active.finish(null);
                SharedPreferences.Editor restore=h.prefs.edit();
                if(pref)restore.putBoolean("quick.web",was);else restore.remove("quick.web");
                if(read)restore.putBoolean("voice.reply",reply);else restore.remove("voice.reply");
                restore.commit();
            });
            t.require(h.getContentResolver().delete(music,null,null)==1,"Remove private demo song");
        }
    }
}
