// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.os.*;
import android.speech.*;
import android.speech.tts.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import static android.view.Gravity.*;
import static android.view.ViewGroup.LayoutParams.*;

/** Explicit foreground voice turns only. No wake lock, wake word, background
 * listening, transcript cache or microphone access before an intentional press. */
final class VoicePad {
    static final int REQUEST=164;
    final Home h;
    final Auku owner;
    Turn turn;
    TextToSpeech speaker;
    String pending="",language="";
    boolean ready;
    int engineId;
    VoicePad(Auku a){owner=a;h=a.h;}
    boolean onPhone(){
        try{return Build.VERSION.SDK_INT>=31&&SpeechRecognizer.isOnDeviceRecognitionAvailable(h);}
        catch(RuntimeException e){return false;}
    }
    boolean system(){
        try{return SpeechRecognizer.isRecognitionAvailable(h);}catch(RuntimeException e){return false;}
    }
    boolean unlocked(){
        KeyguardManager m=h.getSystemService(KeyguardManager.class);
        return !h.isDestroyed()&&!h.isFinishing()&&!h.paused&&(m==null||!m.isDeviceLocked());
    }
    // Prepare the selected local model while the user is still pressing.
    // The microphone is never opened here.
    void prepare(){
        if(h.prefs.getInt("voice.provider",0)==3&&unlocked()&&
           h.checkSelfPermission(Manifest.permission.RECORD_AUDIO)==PackageManager.PERMISSION_GRANTED)LocalEar.warm(h);
    }
    boolean review(float[] scores,boolean embedded){
        float score=scores==null||scores.length==0?-1:scores[0];
        int millionths=!Float.isFinite(score)||score>1?1000001:score<0?-1:Math.round(score*1000000);
        return ((Number)owner.decision(4,millionths,embedded?1:0).get(0)).intValue()!=0;
    }
    void attach(View ask){
        // Keep the original target attached throughout the gesture. Replacing
        // Home before ACTION_UP would lose the release event.
        final int[] pointer={-1};
        ask.setOnTouchListener((v,e)->{
            switch(e.getActionMasked()){
                case MotionEvent.ACTION_DOWN:pointer[0]=e.getPointerId(0);prepare();break;
                case MotionEvent.ACTION_UP:
                    pointer[0]=-1;
                    if(turn!=null&&turn.held)turn.finishInput();
                    break;
                case MotionEvent.ACTION_MOVE:
                    if(turn!=null&&turn.held&&pointer[0]!=-1){
                        int i=e.findPointerIndex(pointer[0]);
                        if(i<0||e.getY(i)<-h.dp(60)||e.getX(i)<-h.dp(60)||e.getX(i)>v.getWidth()+h.dp(60)){
                            cancel();pointer[0]=-1;h.note("Voice cancelled");
                        }
                    }
                    break;
                case MotionEvent.ACTION_POINTER_DOWN:
                case MotionEvent.ACTION_CANCEL:
                    pointer[0]=-1;
                    if(turn!=null&&turn.held)cancel();
                    break;
            }
            return false;
        });
        ask.setOnLongClickListener(v->{
            if(v.getParent()!=null)v.getParent().requestDisallowInterceptTouchEvent(true);
            begin(pointer[0]!=-1,false);
            return true;
        });
    }
    void permissionResult(){
        if(h.checkSelfPermission(Manifest.permission.RECORD_AUDIO)==PackageManager.PERMISSION_GRANTED)
            h.note("Hold Ask auku_ or tap the mic to speak.");
        else h.note("Microphone off. You can still type.");
    }
    void permission(){
        if(h.checkSelfPermission(Manifest.permission.RECORD_AUDIO)==PackageManager.PERMISSION_GRANTED){
            h.note("Ready. Hold Ask auku_ or tap the mic.");return;
        }
        try{h.requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},REQUEST);}
        catch(RuntimeException e){h.note("Enable the microphone in Android app permissions.");}
    }
    void setup(){
        boolean local=onPhone(),device=system();
        ArrayList<String> names=new ArrayList<>();ArrayList<Integer> ids=new ArrayList<>();
        names.add("auku_ English\nOffline on this phone");ids.add(3);
        if(local){names.add("Android on device\nInstalled speech languages");ids.add(1);}
        if(device){names.add("System speech\nMay send voice online");ids.add(2);}
        new AlertDialog.Builder(h,h.dialogStyle())
            .setTitle("Listen for one request")
            .setItems(names.toArray(new String[0]),(d,i)->{
                int provider=ids.get(i);
                if(provider==2){
                    h.ask("Use system speech?","Android’s recognition provider may send your voice online. auku_ listens only after you press a voice control.","Use system speech",()->choose(2));
                }else choose(provider);
            }).setNegativeButton("Cancel",null).show();
    }
    private void choose(int choice){
        h.prefs.edit().putInt("voice.provider",choice).apply();
        if(choice==3)LocalEar.warm(h);
        if(h.page.equals("voice"))owner.preferences();
        permission();
    }
    void begin(boolean held,boolean web){
        if(!unlocked()){h.note("Unlock your phone to use voice.");return;}
        if(turn!=null){turn.finishInput();return;}
        int method=h.prefs.getInt("voice.provider",0);
        if(method==0||method==1&&!onPhone()||method==2&&!system()){setup();return;}
        if(h.checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){
            permission();return;
        }
        owner.stop(true);h.hide();
        Turn t=new Turn(held,web,method!=2);t.embedded=method==3;turn=t;
        t.start();
    }
    void cancel(){
        Turn t=turn;turn=null;
        if(t!=null)t.close();
    }
    void quiet(){
        pending="";
        if(speaker!=null&&ready)try{speaker.stop();}catch(RuntimeException ignored){}
    }
    void pause(){cancel();quiet();}
    void destroy(){
        pause();engineId++;
        if(speaker!=null)try{speaker.shutdown();}catch(RuntimeException ignored){}
        ready=false;speaker=null;
    }
    void aloud(String text,String lang){
        if(!unlocked()||text==null||text.trim().isEmpty()){h.note("There’s no answer to read yet.");return;}
        cancel();quiet();
        pending=text.trim();language=lang==null?"":lang;
        if(speaker==null){
            final int id=++engineId;
            try{
                speaker=new TextToSpeech(h.getApplicationContext(),status->h.main.post(()->{
                    if(id!=engineId||h.isDestroyed())return;
                    if(status!=TextToSpeech.SUCCESS){destroy();h.note("Speech output is unavailable.");return;}
                    ready=true;play();
                }));
            }catch(RuntimeException e){destroy();h.note("Speech output is unavailable.");}
        }else if(ready)play();
    }
    void play(){
        if(!unlocked()||pending.isEmpty()||!ready||speaker==null)return;
        String s=pending;pending="";
        Locale target=language.isEmpty()?Locale.getDefault():Locale.forLanguageTag(language);
        try{
            Voice best=null;int score=-1;
            Set<Voice> voices=speaker.getVoices();
            if(voices!=null)for(Voice v:voices){
                if(v.isNetworkConnectionRequired()||!v.getLocale().getLanguage().equals(target.getLanguage()))continue;
                if(v.getFeatures()!=null&&v.getFeatures().contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED))continue;
                int quality=v.getQuality()+(v.getLocale().getCountry().equals(target.getCountry())?1000:0);
                if(quality>score){best=v;score=quality;}
            }
            if(best==null||speaker.setVoice(best)!=TextToSpeech.SUCCESS)throw new IllegalStateException();
            speaker.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANT)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build());
            int max=Math.min(3000,TextToSpeech.getMaxSpeechInputLength());
            if(s.length()>max){
                int end=s.lastIndexOf(' ',max);
                s=s.substring(0,end>max/2?end:max);
                h.note("Reading the first part");
            }
            if(speaker.speak(s,TextToSpeech.QUEUE_FLUSH,null,"auku")!=TextToSpeech.SUCCESS)throw new IllegalStateException();
        }catch(RuntimeException ex){h.note("Install an offline voice for this language in Android.");}
    }
    void respond(String s){if(h.prefs.getBoolean("voice.reply",true))aloud(s,"");}
    void toggle(String s,String tag){
        if(speaker!=null&&ready&&speaker.isSpeaking()||!pending.isEmpty()){quiet();h.note("Reading stopped");}
        else aloud(s,tag);
    }
    void readButton(String s,String tag){
        LinearLayout row=h.row();h.pad(row,14,0);
        row.setMinimumHeight(h.dp(48));row.setGravity(CENTER);
        row.addView(h.glyph("Speak",20,h.accent),h.lp(25,27));h.space(row,8);
        row.addView(h.label("Read aloud",14,h.fg,true));
        h.button(row,"Read aloud or stop",h.panel,28,h.line,()->toggle(s,tag));h.add(row);
    }
    final class Turn implements RecognitionListener {
        final boolean held,web,local;
        final int generation=h.generation;
        SpeechRecognizer decoder;
        AudioFocusRequest duck;
        void lowerMusic(){
            try{
                AudioManager audio=h.getSystemService(AudioManager.class);
                if(audio==null||!audio.isMusicActive())return;
                AudioFocusRequest request=new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
                    .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANT)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
                    .setOnAudioFocusChangeListener(change->{
                        if(change==AudioManager.AUDIOFOCUS_LOSS&&live())cancel();
                    },h.main).build();
                if(audio.requestAudioFocus(request)==AudioManager.AUDIOFOCUS_REQUEST_GRANTED)duck=request;
            }catch(RuntimeException ignored){}
        }
        void restoreMusic(){
            if(duck!=null)try{h.getSystemService(AudioManager.class).abandonAudioFocusRequest(duck);}
            catch(RuntimeException ignored){}finally{duck=null;}
        }
        LocalEar ear;
        boolean embedded;
        TextView state,words;
        Pulse pulse;
        FrameLayout surface;
        boolean ended,started;
        final Runnable timeout=()->{if(live())fail("No response from speech recognition. Try again.");};
        Turn(boolean hold,boolean online,boolean offline){held=hold;web=online;local=offline;}
        boolean live(){return turn==this&&h.generation==generation&&!h.paused;}
        void render(){
                surface=new FrameLayout(h);
                surface.setBackgroundColor(h.bg);surface.setClickable(true);surface.setFocusableInTouchMode(true);
                ScrollView scroll=new ScrollView(h);scroll.setFillViewport(true);
                LinearLayout card=h.col();card.setGravity(CENTER);
                h.pad(card,Math.max(23,(h.width()-520)/2),18);
                TextView label=h.tag(web?"auku_   /   web query":"auku_   /   voice");label.setGravity(CENTER);h.add(card,label);
                h.space(card,12);
                pulse=new Pulse(h);card.addView(pulse,h.lp(MATCH_PARENT,h.height()<560?72:146));
                state=h.label("Getting ready…",27,h.fg,true);state.setGravity(CENTER);
                state.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
                h.add(card,state);h.space(card,14);
                words=h.label(held?"Release to finish  ·  Slide up to cancel":"Speak, then pause or tap Done",16,h.sub,false);
                words.setGravity(CENTER);words.setMaxLines(5);h.add(card,words);h.space(card,32);
                if(!held){h.add(card,h.pill("Done",true,this::finishInput));h.space(card,9);}
                h.add(card,h.pill("Cancel",false,VoicePad.this::cancel));h.space(card,18);
                TextView foot=h.label(embedded?"auku_ English  ·  Offline":local?"On-device recognition":"System speech  ·  May use the internet",13,h.sub,false);
                foot.setGravity(CENTER);h.add(card,foot);
                scroll.addView(card,new FrameLayout.LayoutParams(MATCH_PARENT,WRAP_CONTENT));surface.addView(scroll);
                h.root.addView(surface,new FrameLayout.LayoutParams(MATCH_PARENT,MATCH_PARENT));surface.requestFocus();
                h.scroll.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        }
        void start(){
            try{
                render();lowerMusic();
                if(embedded){
                    ear=new LocalEar(h,this,held);h.main.postDelayed(timeout,31000);ear.start();return;
                }
                decoder=local&&Build.VERSION.SDK_INT>=31?SpeechRecognizer.createOnDeviceSpeechRecognizer(h):SpeechRecognizer.createSpeechRecognizer(h);
                decoder.setRecognitionListener(this);
                Intent request=new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS,true)
                    .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS,3)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE,h.prefs.getString("voice.locale",Locale.getDefault().toLanguageTag()))
                    .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE,local);
                h.main.postDelayed(timeout,22000);
                decoder.startListening(request);
            }catch(RuntimeException e){fail("Speech is unavailable. Try another option in Voice settings.");}
        }
        void finishInput(){
            if(!live()||ended)return;
            if(!started){fail("Wait for Listening before you speak.");return;}
            ended=true;state.setText("Finishing…");pulse.finish();
            try{if(ear!=null)ear.stop();else decoder.stopListening();h.main.removeCallbacks(timeout);h.main.postDelayed(timeout,embedded?15500:6500);}
            catch(RuntimeException e){fail("Tap the microphone to try again.");}
        }
        void close(){
            h.main.removeCallbacks(timeout);restoreMusic();
            if(pulse!=null)pulse.finish();
            if(ear!=null){ear.cancel();ear=null;}
            if(decoder!=null){
                try{decoder.cancel();}catch(RuntimeException ignored){}
                try{decoder.destroy();}catch(RuntimeException ignored){}
                decoder=null;
            }
            if(surface!=null&&surface.getParent()==h.root)h.root.removeView(surface);
            if(h.scroll!=null)h.scroll.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_AUTO);
        }
        void fail(String s){if(turn==this){cancel();h.note(s);}}
        public void onReadyForSpeech(Bundle p){if(live()&&!ended){started=true;state.setText("Listening");}}
        public void onBeginningOfSpeech(){if(live()&&!ended){started=true;state.setText("Listening");}}
        public void onRmsChanged(float db){if(live()&&!ended)pulse.level=Math.max(0,Math.min(1,(db+3f)/13f));}
        public void onBufferReceived(byte[] bytes){}
        public void onEvent(int event,Bundle data){}
        public void onEndOfSpeech(){
            if(!live())return;
            ended=true;state.setText("Finishing…");pulse.finish();
            h.main.removeCallbacks(timeout);h.main.postDelayed(timeout,embedded?15500:6500);
        }
        public void onError(int reason){
            if(!live())return;
            String message;
            switch(reason){
                case SpeechRecognizer.ERROR_AUDIO:message=embedded?"Check the mic and free space, or change the speech provider.":"Microphone unavailable. Close other recording apps.";break;
                case SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS:message="Check microphone permission in Android.";break;
                case SpeechRecognizer.ERROR_NETWORK:case SpeechRecognizer.ERROR_NETWORK_TIMEOUT:message="Speech connection failed. Try on-device speech.";break;
                case SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED:case SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE:
                    message="Speech model missing. Change the voice language or provider.";break;
                case SpeechRecognizer.ERROR_RECOGNIZER_BUSY:message="Speech service is busy. Try again.";break;
                default:message="I didn’t catch that. Tap the microphone to try again.";
            }
            fail(message);
        }
        String top(Bundle data){
            if(data==null)return "";
            ArrayList<String> r=data.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
            return r==null||r.isEmpty()||r.get(0)==null?"":r.get(0).trim();
        }
        public void onPartialResults(Bundle data){
            if(!live()||ended)return;
            String s=top(data);
            if(!s.isEmpty())words.setText(s);
        }
        public void onResults(Bundle data){
            if(!live())return;
            String result=top(data);
            float[] scores=data==null?null:data.getFloatArray(SpeechRecognizer.CONFIDENCE_SCORES);
            boolean low=review(scores,embedded);
            cancel();
            if(unlocked())owner.heard(result,web,low);
        }
    }
    static final class Pulse extends View {
        final Home h;
        final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
        float level,actual;
        boolean stopped;
        Pulse(Home h){super(h);this.h=h;p.setStrokeCap(Paint.Cap.ROUND);p.setColor(h.accent);}
        void finish(){stopped=true;level=0;invalidate();}
        @Override protected void onDraw(Canvas c){
            float d=Math.min(getWidth()/33f,h.dp(9)),cy=getHeight()*.5f;
            actual+=(level-actual)*.23f;
            p.setStrokeWidth(Math.max(h.dp(2),d*.48f));
            double t=SystemClock.uptimeMillis()*.005;
            for(int i=-13;i<=13;i++){
                double w=Math.cos(Math.abs(i)*.111);
                float y=stopped?0:(float)(w*(.2+.8*actual)*cy*.81*(.24+.76*Math.abs(Math.cos(i*.38-t)*Math.sin(t*.7+i*.23))));
                float x=getWidth()*.5f+i*d;c.drawLine(x,cy-y,x,cy+y,p);
            }
            if(!stopped)postInvalidateOnAnimation();
        }
    }
}
