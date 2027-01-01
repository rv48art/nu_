// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.media.*;
import android.net.Uri;
import android.os.*;
import android.provider.*;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.util.*;

final class Music {
    static final int PICK=165;
    final Auku owner;
    final Home h;
    String title="";
    Music(Auku a){owner=a;h=a.h;}
    static Intent request(String words){
        return new Intent(MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH)
            .putExtra(SearchManager.QUERY,words).putExtra(MediaStore.EXTRA_MEDIA_FOCUS,"vnd.android.cursor.item/*");
    }
    void song(String q){
        title=q.trim();
        if(title.isEmpty()){show();return;}
        if(title.length()>240||WebSearch.sensitive(title)){
            h.note("Use a short artist or song name without private details.");show();return;
        }
        h.hide();
        if(h.start(request(title)))return;
        h.note("No player accepts song searches. Choose a file or open your music app.");show();
    }
    boolean library(){
        return h.start(Intent.makeMainSelectorActivity(Intent.ACTION_MAIN,Intent.CATEGORY_APP_MUSIC));
    }
    static int key(String action){
        switch(action){
            case "resume":case "play":return KeyEvent.KEYCODE_MEDIA_PLAY;
            case "pause":return KeyEvent.KEYCODE_MEDIA_PAUSE;
            case "stop":return KeyEvent.KEYCODE_MEDIA_STOP;
            case "previous":return KeyEvent.KEYCODE_MEDIA_PREVIOUS;
            case "next":return KeyEvent.KEYCODE_MEDIA_NEXT;
            default:return 0;
        }
    }
    void command(String action){
        owner.voice.quiet();
        if(Playback.active!=null){
            Playback.active.command(action);
            if("auku".equals(h.page))show();
            if("stop".equals(action))h.note("Playback stopped");
            return;
        }
        int code=key(action);
        if(code==0)return;
        AudioManager m=h.getSystemService(AudioManager.class);
        try{
            if(action.equals("play")&&!m.isMusicActive()){
                // An empty MEDIA_PLAY_FROM_SEARCH requests automatic music in
                // compatible libraries. Resume targets the active player only.
                if(h.start(request("")))return;
            }
            long when=SystemClock.uptimeMillis();
            m.dispatchMediaKeyEvent(new KeyEvent(when,when,KeyEvent.ACTION_DOWN,code,0));
            m.dispatchMediaKeyEvent(new KeyEvent(when,SystemClock.uptimeMillis(),KeyEvent.ACTION_UP,code,0));
            h.note("Sent to the current player");
            if(code==KeyEvent.KEYCODE_MEDIA_PLAY){
                int turn=h.generation;
                h.main.postDelayed(()->{
                    if(h.paused||turn!=h.generation||Playback.active!=null||h.isDestroyed())return;
                    if(!m.isMusicActive()){show();h.note("Choose a player or an audio file.");}
                },1300);
            }
        }catch(RuntimeException e){h.note("Open a player to use media controls.");}
    }
    void pick(){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("audio/*").addCategory(Intent.CATEGORY_OPENABLE)
            .putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try{h.startActivityForResult(i,PICK);}catch(RuntimeException e){h.note("No file picker available.");}
    }
    void picked(Intent data){
        if(data==null)return;
        ClipData selection=data.getClipData();
        int n=selection==null?1:selection.getItemCount();
        if(n<1||n>Playback.LIMIT){h.note("Select up to "+Playback.LIMIT+" tracks.");return;}
        ClipData safe=null;
        for(int i=0;i<n;i++){
            Uri u=selection==null?data.getData():selection.getItemAt(i).getUri();
            if(u==null||!"content".equals(u.getScheme())||u.getAuthority()==null){h.note("Choose a local audio file.");return;}
            if(safe==null)safe=ClipData.newRawUri("Music",u);else safe.addItem(new ClipData.Item(u));
        }
        Intent intent=new Intent(h,Playback.class).setAction(Playback.LOAD).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        intent.setClipData(safe);
        // onActivityResult can precede onResume. Defer until Home is visible.
        int token=h.generation;
        h.main.post(()->{
            if(h.paused||h.isDestroyed()||h.generation!=token)return;
            try{h.startForegroundService(intent);show();}
            catch(RuntimeException e){h.note("Android did not start playback.");}
        });
    }
    static String duration(int ms){int s=ms/1000;return String.format(Locale.ROOT,"%d:%02d",s/60,s%60);}
    void show(){
        h.screen("music",()->owner.open(false));
        h.heading("Music","Mic","Speak to auku_",()->owner.voice.begin(false,false));
        LinearLayout card=h.col();card.setBackground(h.shape(h.panel,26,h.line));h.pad(card,16,19);card.setGravity(Gravity.CENTER_HORIZONTAL);
        h.add(card);
        TextView tag=h.tag("Now playing");tag.setGravity(Gravity.CENTER);h.add(card,tag);h.space(card,12);
        card.addView(h.glyph("Shamwui",53,h.accent),h.lp(64,67));h.space(card,9);
        TextView status=h.label("Current player",21,h.fg,true);status.setGravity(Gravity.CENTER);h.add(card,status);
        TextView progress=h.label("",13,h.sub,false);progress.setGravity(Gravity.CENTER);h.space(card,7);h.add(card,progress);
        SeekBar seek=new SeekBar(h);seek.setMax(1000);seek.setContentDescription("Track position");
        seek.setThumbTintList(android.content.res.ColorStateList.valueOf(h.accent));
        seek.setProgressTintList(android.content.res.ColorStateList.valueOf(h.accent));
        card.addView(seek,h.lp(Ui.ALL,44));
        boolean[] dragging={false};
        seek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
            public void onStartTrackingTouch(SeekBar s){dragging[0]=true;}
            public void onStopTrackingTouch(SeekBar s){dragging[0]=false;Playback p=Playback.active;if(p!=null)p.seek((long)p.duration()*s.getProgress()/1000);}
            public void onProgressChanged(SeekBar s,int i,boolean user){
                Playback p=Playback.active;
                if(user&&p!=null&&p.ready){progress.setText(duration((int)(p.duration()*(i/1000.0)))+" / "+duration(p.duration()));if(!dragging[0])p.seek((long)p.duration()*i/1000);}
            }
        });
        LinearLayout row=h.row();row.setGravity(Gravity.CENTER);
        String[] glyph={"Previous","Play","Pause","NextTrack","Stop"};
        String[] names={"Previous track","Resume music","Pause music","Next track","Stop music"};
        String[] verbs={"previous","resume","pause","next","stop"};
        for(int i=0;i<verbs.length;i++){
            int id=i;
            View v=h.glyph(glyph[i],24,i==1?h.bg:h.fg);
            h.button(v,names[i],i==1?h.accent:h.panel,28,0,()->command(verbs[id]));
            row.addView(v,h.wt(50,1));
        }
        h.space(card,8);h.add(card,row);
        h.gap(15);
        h.pair("Music app",()->{if(!library())h.note("No default music app.");},"Choose audio",this::pick);
        h.section("Play by name");
        LinearLayout input=h.row();
        EditText name=h.field(title,"Song or artist",false,240);
        h.edits(name,s->title=s);h.grow(input,name);h.space(input,9);
        name.setImeOptions(EditorInfo.IME_ACTION_SEARCH|EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING);
        name.setOnEditorActionListener((v,a,e)->{if(a==EditorInfo.IME_ACTION_SEARCH||a==EditorInfo.IME_ACTION_DONE)song(title);return true;});
        View go=h.glyph("Play",22,h.bg);h.button(go,"Play song in a music app",h.accent,28,0,()->song(title));
        input.addView(go,h.lp(52,52));h.add(input);h.gap(11);
        h.hint("Song searches go to your music app. It may use the internet. Choose audio to play up to 48 files in auku_.");h.gap(12);
        h.option("Bluetooth","Audio devices","Bluetooth, casting and Wi-Fi",owner::devices);
        h.option("Speak","Volume",null,()->h.settings(Build.VERSION.SDK_INT>=29?Settings.Panel.ACTION_VOLUME:Settings.ACTION_SOUND_SETTINGS));
        int token=h.generation;
        status.post(new Runnable(){public void run(){
            if(h.isDestroyed()||token!=h.generation||!status.isAttachedToWindow())return;
            Playback p=Playback.active;
            if(!h.paused){
                String a=p==null?"Current player":p.title;
                if(!status.getText().toString().equals(a))status.setText(a);
                if(!dragging[0]){
                    int n=p==null?0:p.duration(),pos=p==null?0:p.position();
                    String s=p==null?"Controls the last active app":!p.ready?"Preparing…":(p.playing?"Playing   ":"Paused   ")+duration(pos)+" / "+duration(n);
                    if(!progress.getText().toString().equals(s))progress.setText(s);
                    seek.setVisibility(n>0?View.VISIBLE:View.GONE);
                    if(n>0)seek.setProgress((int)(pos*1000L/n));
                }
            }
            status.postDelayed(this,450);
        }});
    }
}
