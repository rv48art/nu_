// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.content.pm.*;
import android.os.*;
import android.view.*;
import android.view.accessibility.*;
import java.util.*;
import java.io.*;
import java.nio.*;

final class SpeechCases {
    final Smoke t;
    final Home h;
    SpeechCases(Smoke s){t=s;h=s.h;}
    void qa(boolean pass,String msg){t.require(pass,msg);}
    static short[] wave(byte[] data){
        ByteBuffer b=ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
        if(b.getInt()!=0x46464952||b.getInt()<36||b.getInt()!=0x45564157)throw new AssertionError("Container");
        boolean pcm=false;
        while(b.remaining()>=8){
            int tag=b.getInt(),n=b.getInt(),offset=b.position();
            if(n<0||n>b.remaining())throw new AssertionError("Length");
            if(tag==0x20746d66){
                pcm=b.getShort()==1&&b.getShort()==1&&b.getInt()==16000&&b.getInt()==32000&&b.getShort()==2&&b.getShort()==16;
            }else if(tag==0x61746164){
                if(!pcm||n%2!=0)throw new AssertionError("PCM");
                short[] out=new short[n/2];b.asShortBuffer().get(out);return out;
            }
            b.position(offset+n+(n&1));
        }
        throw new AssertionError("Wave data");
    }
    void run()throws Exception{
        qa(!t.privateUi&&(Build.HARDWARE.startsWith("ranchu")||Build.HARDWARE.startsWith("goldfish")),"Lab only");
        qa(h.checkSelfPermission("android.permission.RECORD_AUDIO")!=PackageManager.PERMISSION_GRANTED,"No mic access");
        qa(h.prefs.getInt("voice.provider",0)==0,"Guest speech setup must be new");
        t.until(()->h.auku.grammar.isDone(),25,"grammar");
        if(t.suite.equals("tour")||t.suite.equals("aliases")){new Tour(this).run();return;}
        if(t.suite.equals("names")){names();return;}
        if(t.suite.equals("pipeline")){pipeline();return;}
        if(t.suite.equals("gesture")){
            gesture();return;
        }
        String[] want={"open","play","pause","chat","bluetooth","open","next","knowledge","translate","open","play","web"};
        String[] prompts={"open the camera","play music","pause the music","show my games","connect my headphones","open calendar","next song","what is the moon","translate good morning to spanish","open guard","open my music","search the web for paris"};
        int exact=0,intents=0,total=0;
        long ms=SystemClock.elapsedRealtime();
        for(int v=0;v<2;v++)for(int i=0;i<prompts.length;i++){
            int index=i;
            short[] samples=wave(NuSceneFixture.bytes(t.getContext().getAssets().open("spoken/phrase_"+v+"_"+i+".wav")));
            long start=SystemClock.elapsedRealtime();
            try(LocalEar.Stream stream=new LocalEar.Stream(h)){
                short[] part=new short[1600];boolean heard=false;
                for(int at=0;at<samples.length;at+=part.length){
                    int n=Math.min(part.length,samples.length-at);System.arraycopy(samples,at,part,0,n);
                    heard|=stream.feed(part,n);
                    if(at%6400==0)stream.partial();
                }
                String result=stream.finish();
                Command c=h.auku.grammar.get().parse(result);
                boolean correct=result.equals(prompts[index]);
                boolean action=c.action.equals(want[index]);
                if(i==3)action=correct;
                if(i==10)action=correct&&c.action.equals("open");
                t.say(String.format(Locale.ROOT,"Voice %d · %02d   %s   %s  %.2f   %d ms",v,i,result,c.action,stream.score(),SystemClock.elapsedRealtime()-start));
                if(correct)exact++;if(action)intents++;total++;
                qa(stream.score()>=0&&stream.score()<=1,"Speech confidence");
            }
        }
        t.say("Actual audio decoding · "+exact+" / "+total+" exact transcripts · "+intents+" matching command categories · "+(SystemClock.elapsedRealtime()-ms)+" ms");
        qa(exact>=16&&intents>=18,"Review recognition quality");
        qa(h.checkSelfPermission("android.permission.RECORD_AUDIO")!=PackageManager.PERMISSION_GRANTED,"Still no microphone permission granted");
        t.say("PASS  Bundled CPU speech recognition from two synthetic voices. No live recording.");
    }
    VoicePad.Turn listen(boolean hold){
        VoicePad v=h.auku.voice;
        VoicePad.Turn turn=v.new Turn(hold,false,true);
        t.ui(()->{
            v.cancel();
            v.turn=turn;turn.embedded=true;turn.render();
            turn.ear=new LocalEar(h,turn,hold);
            turn.onReadyForSpeech(new Bundle());
        });
        return turn;
    }
    void names()throws Exception{
        for(int v=0;v<2;v++)for(int i=12;i<=24;i++){
            short[] samples=wave(NuSceneFixture.bytes(t.getContext().getAssets().open("spoken/phrase_"+v+"_"+i+".wav")));
            try(LocalEar.Stream stream=new LocalEar.Stream(h)){
                for(int at=0;at<samples.length;at+=1600){
                    short[] part=Arrays.copyOfRange(samples,at,Math.min(samples.length,at+1600));
                    stream.feed(part,part.length);
                }
                String result=stream.finish();
                Command c=h.auku.grammar.get().parse(result);
                t.say(String.format(Locale.ROOT,"Name %d · %02d   %s   %s  %.2f   %s",v,i,result,c.action,stream.score(),
                    h.auku.voice.review(new float[]{stream.score()},true)?"review":"decoded"));
                qa(stream.score()>=0&&stream.score()<=1,"Speech confidence");
            }
        }
        qa(h.checkSelfPermission("android.permission.RECORD_AUDIO")!=PackageManager.PERMISSION_GRANTED,"No real microphone");
        t.say("PASS  Vocabulary diagnostics only. No action was executed.");
    }
    void pipeline()throws Exception{
        qa(h.auku.voice.review(new float[]{.61f},true),"Low confidence requires review");
        qa(!h.auku.voice.review(new float[]{.86f},true),"Clear result");
        qa(h.auku.voice.review(null,true)&&h.auku.voice.review(new float[0],true)&&h.auku.voice.review(new float[]{Float.NaN},true),"No local score");
        qa(!h.auku.voice.review(new float[]{-1},false)&&h.auku.voice.review(new float[]{.6f},false),"System confidence handling");
        VoicePad.Turn cancelled=listen(true);
        LocalEar prior=cancelled.ear;
        prior.input(new short[1600],1600);
        short[] retained=prior.packets.peek();
        retained[25]=690;
        t.ui(()->h.auku.voice.cancel());
        qa(retained[25]==0&&prior.cancelled,"Cancel wipes buffered audio");
        t.ui(()->cancelled.onResults(LocalEar.result("open the camera",1)));
        t.checkPage("home");
        VoicePad.Turn review=listen(false);
        t.ui(()->review.onResults(LocalEar.result("how's the music",.61f)));
        t.checkPage("auku");
        qa(t.is(()->h.auku.composer.getText().toString().equals("how's the music")&&h.auku.active==null),"Low score leaves an editable draft");
        t.snap("CheckWords");
        t.ui(h::home);
        short[] samples=wave(NuSceneFixture.bytes(t.getContext().getAssets().open("spoken/phrase_0_10.wav")));
        long start=SystemClock.elapsedRealtime();
        VoicePad.Turn turn=listen(true);
        LocalEar engine=turn.ear;
        LocalEar.CPU.execute(engine::decode);
        t.say("Prepared the actual foreground voice panel in "+(SystemClock.elapsedRealtime()-start)+" ms");
        t.snap("VoiceListening");
        for(int at=0;at<samples.length;at+=1600){
            short[] part=Arrays.copyOfRange(samples,at,Math.min(samples.length,at+1600));
            engine.input(part,part.length);
            Arrays.fill(part,(short)0);
            SystemClock.sleep(100);
        }
        t.ui(turn::finishInput);
        engine.end();
        t.until(()->h.auku.voice.turn==null,20,"recognition");
        t.until(()->h.page.equals("music"),10,"open my music");
        t.snap("VoiceMusic");
        qa(engine.packets.isEmpty()||engine.packets.peek().length==0,"No buffered audio after dispatch");
        qa(h.checkSelfPermission("android.permission.RECORD_AUDIO")!=PackageManager.PERMISSION_GRANTED,"No real microphone");
        t.say("PASS  Synthetic voice through the bounded queue, decoder, confidence check, nu_ route and visible music controls");
    }
    void gesture()throws Exception{
        t.getUiAutomation();
        t.waitForIdleSync();SystemClock.sleep(710);
        long press=SystemClock.uptimeMillis();
        t.ui(()->{
            View ask=t.find(h.root,"Ask auku_");
            MotionEvent e=MotionEvent.obtain(press,press,MotionEvent.ACTION_DOWN,ask.getWidth()/2f,ask.getHeight()/2f,0);
            try{ask.dispatchTouchEvent(e);}finally{e.recycle();}
        });
        SystemClock.sleep(1200);
        t.ui(()->{
            View ask=t.find(h.root,"Ask auku_");
            MotionEvent e=MotionEvent.obtain(press,SystemClock.uptimeMillis(),MotionEvent.ACTION_UP,ask.getWidth()/2f,ask.getHeight()/2f,0);
            try{ask.dispatchTouchEvent(e);}finally{e.recycle();}
        });
        t.waitForIdleSync();
        AccessibilityNodeInfo top=t.getUiAutomation().getRootInActiveWindow();
        t.say("Expected chooser, visible page "+h.page+" focused "+t.is(h::hasWindowFocus)+" pref "+h.prefs.getInt("voice.provider",0));
        qa(top!=null&&(!top.findAccessibilityNodeInfosByText("auku_ English").isEmpty()||!top.findAccessibilityNodeInfosByText("Listen for one request").isEmpty()),"Holding Ask auku_ opens private speech options");
        if(t.suite.equals("tour"))SystemClock.sleep(2250);
        t.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK);t.waitForIdleSync();
        t.checkPage("home");
        qa(h.checkSelfPermission("android.permission.RECORD_AUDIO")!=PackageManager.PERMISSION_GRANTED,"No microphone permission granted");
        t.say("PASS  Long press opens the speech choice. Cancel preserves the Home screen and mic permission.");
    }
    static final class NuSceneFixture {
        static byte[] bytes(InputStream input)throws Exception{
            try(InputStream f=input;ByteArrayOutputStream data=new ByteArrayOutputStream()){
                byte[] b=new byte[4096];int n;
                while((n=f.read(b))!=-1)data.write(b,0,n);
                return data.toByteArray();
            }
        }
    }
}
