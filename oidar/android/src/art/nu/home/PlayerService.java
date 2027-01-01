// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.media.*;
import android.media.session.*;
import android.os.*;
import android.view.Surface;
import java.util.*;
import static android.media.session.PlaybackState.*;

/** All visible state, audio focus and transport decisions run on the main thread.
 * The decoder has its own looper. A superseded preparation can never start. */
public final class PlayerService extends Service {
    static final String CHANNEL="oidar.media",LOAD="art.nu.oidar.LOAD",SHOW="art.nu.oidar.NOW";
    static final int NOTICE=248;
    static PlayerService current;
    static Selection pending;
    static long sequence;
    static String problem="";
    static final class Selection {
        final List<Recording> queue;
        final int index,station;
        final long id;
        Selection(List<Recording> q,int i,int s){
            queue=new ArrayList<>(q);index=i;station=s;id=++sequence;
        }
    }
    static void start(Context c,List<Recording> queue,int selected,int station){
        if(queue==null||queue.isEmpty()||queue.size()>1000||selected<0||selected>=queue.size())return;
        if(queue.get(selected).collection())return;
        problem="";
        Selection next=new Selection(queue,selected,station);
        pending=next;
        try{
            c.startForegroundService(new Intent(c,PlayerService.class).setAction(LOAD).putExtra("request",next.id));
        }catch(RuntimeException refused){pending=null;problem="Open Oidar and tap Play to try again.";}
    }
    final Handler ui=new Handler(Looper.getMainLooper());
    final HandlerThread codec=new HandlerThread("Oidar player");
    Handler worker;
    final AudioAttributes music=new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
        .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build();
    AudioFocusRequest focus;
    AudioManager audio;
    MediaSession session;
    RecordShelf shelf;
    OidarRules rules;
    List<Recording> queue=new ArrayList<>();
    Recording item;
    int index,station=-1,phase,position,length,buffer,width,height,completed,repeat;
    long timer=-1;
    boolean shuffle,breakNow,focused,recover,canPlay=true,dead;
    float speed=1f;
    volatile int generation;
    volatile Surface surface;
    MediaPlayer decoder; // codec looper only
    final Random random=new Random();
    final Runnable pausedTimeout=()->{if(phase!=2)finish();};
    final Runnable loadTimeout=()->{if(phase==1)error("Timed out. Check the source or your connection.");};
    final BroadcastReceiver unplug=new BroadcastReceiver(){
        public void onReceive(Context c,Intent i){
            if(AudioManager.ACTION_AUDIO_BECOMING_NOISY.equals(i.getAction()))pause(false);
        }
    };
    public IBinder onBind(Intent i){return null;}
    @Override public void onCreate(){
        super.onCreate();
        current=this;
        shelf=RecordShelf.loaded;
        if(shelf!=null)rules=shelf.rules;
        codec.start();worker=new Handler(codec.getLooper());
        audio=getSystemService(AudioManager.class);
        NotificationChannel n=new NotificationChannel(CHANNEL,"Oidar playback",NotificationManager.IMPORTANCE_LOW);
        n.setSound(null,null);n.setShowBadge(false);
        getSystemService(NotificationManager.class).createNotificationChannel(n);
        focus=new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(music)
            .setWillPauseWhenDucked(true).setOnAudioFocusChangeListener(change->{
                if(dead)return;
                if(change==AudioManager.AUDIOFOCUS_GAIN){
                    focused=true;
                    if(recover){recover=false;play();}
                }else if(change<0)pause(change==AudioManager.AUDIOFOCUS_LOSS_TRANSIENT||change==AudioManager.AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK);
            },ui).build();
        IntentFilter filter=new IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY);
        if(Build.VERSION.SDK_INT>=33)registerReceiver(unplug,filter,Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(unplug,filter);
        session=new MediaSession(this,"Oidar");
        session.setCallback(new MediaSession.Callback(){
            @Override public void onPause(){command(2);}
            @Override public void onPlay(){command(1);}
            @Override public void onStop(){finish();}
            @Override public void onSkipToPrevious(){advance(-1);}
            @Override public void onSkipToNext(){advance(1);}
            @Override public void onSeekTo(long ms){if(ms>=0&&ms<=Integer.MAX_VALUE)seek((int)ms);}
        },ui);
        session.setActive(true);
    }
    @Override public int onStartCommand(Intent intent,int flags,int startId){
        if(intent==null||shelf==null||dead){finish();return START_NOT_STICKY;}
        String op=intent.getAction();
        if(LOAD.equals(op)){
            Selection next=pending;
            if(next!=null&&next.id==intent.getLongExtra("request",-1)){
                bookmark();pending=null;queue=next.queue;index=next.index;station=next.station;
                repeat=shelf.prefs.getInt("repeat",0);shuffle=shelf.prefs.getBoolean("shuffle",false);
                completed=0;speed=1f;open(queue.get(index),false);
            }else if(item==null&&pending==null)finish();
        }else if(item!=null){
            if("previous".equals(op))advance(-1);
            else if("next".equals(op))advance(1);
            else if("pause".equals(op))command(2);
            else if("play".equals(op))command(1);
            else if("stop".equals(op))finish();
        }else finish();
        return START_NOT_STICKY;
    }
    void publish(){
        if(dead||item==null)return;
        long actions=ACTION_PLAY|ACTION_PAUSE|ACTION_PLAY_PAUSE|ACTION_STOP;
        if(!breakNow&&!item.live()&&length>0)actions|=ACTION_SEEK_TO;
        if(queue.size()>1||breakNow)actions|=ACTION_SKIP_TO_NEXT|ACTION_SKIP_TO_PREVIOUS;
        int state=phase==2?STATE_PLAYING:phase==1?STATE_BUFFERING:phase==3?STATE_PAUSED:phase==5?STATE_ERROR:STATE_STOPPED;
        session.setPlaybackState(new PlaybackState.Builder().setActions(actions)
            .setState(state,position,phase==2?speed:0).build());
        session.setMetadata(new MediaMetadata.Builder().putString(MediaMetadata.METADATA_KEY_TITLE,item.title)
            .putString(MediaMetadata.METADATA_KEY_ARTIST,item.by).putLong(MediaMetadata.METADATA_KEY_DURATION,item.live()?-1:length).build());
        Notification note=notification();
        if(Build.VERSION.SDK_INT>=29)startForeground(NOTICE,note,ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
        else startForeground(NOTICE,note);
    }
    PendingIntent operation(String task){
        return PendingIntent.getService(this,task.hashCode(),new Intent(this,PlayerService.class).setAction(task),
            PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
    }
    Notification notification(){
        boolean run=phase==2||phase==1&&canPlay;
        PendingIntent show=PendingIntent.getActivity(this,0,new Intent(this,Oidar.class).setAction(SHOW)
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP|Intent.FLAG_ACTIVITY_CLEAR_TOP),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        return new Notification.Builder(this,CHANNEL).setVisibility(Notification.VISIBILITY_PRIVATE)
            .setContentTitle(item.title).setContentText(status()).setSmallIcon(android.R.drawable.ic_media_play)
            .setContentIntent(show).setOnlyAlertOnce(true).setOngoing(run)
            .setDeleteIntent(operation("stop")).setShowWhen(false)
            .setStyle(new Notification.MediaStyle().setMediaSession(session.getSessionToken()).setShowActionsInCompactView(0,1,2))
            .addAction(android.R.drawable.ic_media_previous,"Previous",operation("previous"))
            .addAction(run?android.R.drawable.ic_media_pause:android.R.drawable.ic_media_play,run?"Pause":"Play",operation(run?"pause":"play"))
            .addAction(android.R.drawable.ic_media_next,"Next",operation("next"))
            .addAction(android.R.drawable.ic_menu_close_clear_cancel,"Stop",operation("stop")).build();
    }
    String status(){
        if(!problem.isEmpty())return problem;
        if(phase==1)return "Connecting…";
        if(phase==2)return item.live()?"Live":"Playing";
        if(phase==3)return "Paused";
        if(phase==4)return "Finished";
        return "Oidar";
    }
    void open(Recording song,boolean spot){
        if(dead)return;
        generation++;int id=generation;
        item=song;breakNow=spot;
        position=length=width=height=buffer=0;
        problem="";phase=1;recover=false;canPlay=true;
        ui.removeCallbacks(loadTimeout);ui.removeCallbacks(pausedTimeout);
        ui.removeCallbacks(tick);ui.postDelayed(loadTimeout,24000);
        publish();
        worker.post(()->{
            releasePlayer();
            if(generation!=id)return;
            try{
                MediaPlayer media=new MediaPlayer();decoder=media;
                media.setAudioAttributes(music);media.setWakeMode(this,PowerManager.PARTIAL_WAKE_LOCK);
                media.setOnErrorListener((player,what,extra)->{
                    ui.post(()->{if(id==generation)error("Cannot play this media. Try a direct audio, video or HLS link.");});return true;
                });
                media.setOnPreparedListener(player->{
                    if(id!=generation)return;
                    int dur=Math.max(0,player.getDuration());
                    int w=player.getVideoWidth(),h=player.getVideoHeight();
                    ui.post(()->{if(id==generation)prepared(dur,w,h);});
                });
                media.setOnVideoSizeChangedListener((player,w,h)->ui.post(()->{if(id==generation){width=w;height=h;}}));
                media.setOnCompletionListener(player->ui.post(()->{if(id==generation)ended();}));
                media.setOnBufferingUpdateListener((player,value)->ui.post(()->{if(id==generation)buffer=value;}));
                Surface screen=surface;
                if(screen!=null&&screen.isValid())media.setSurface(screen);
                shelf.source(media,song);
                if(id!=generation){releasePlayer();return;}
                media.prepareAsync();
            }catch(Exception e){ui.post(()->{if(id==generation)error("Source unavailable. Check your connection or reconnect the file.");});}
        });
    }
    void prepared(int duration,int w,int h){
        if(phase!=1||dead)return;
        ui.removeCallbacks(loadTimeout);length=duration;width=w;height=h;phase=3;
        int saved=!breakNow&&item.kind!=Recording.SONG?shelf.prefs.getInt("resume."+item.key,0):0;
        int resume=rules.bookmark(saved,length,item.live());if(resume>0)seek(resume);
        if(canPlay)play();else{publish();ui.postDelayed(pausedTimeout,600000);}
    }
    void command(int what){
        if(dead||item==null)return;
        if(phase==1&&what!=3){canPlay=what==1||what==0&&!canPlay;publish();return;}
        switch(rules.action(phase,what,true)){
            case "resume":play();break;
            case "prepare":open(item,breakNow);break;
            case "pause":pause(false);break;
            case "stop":finish();break;
        }
    }
    void play(){
        if(dead||phase!=3)return;
        if(!focused)focused=audio.requestAudioFocus(focus)==AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
        if(!focused){problem="Audio is busy. Tap Play when ready.";publish();return;}
        problem="";int id=generation;float rate=item.live()||breakNow?1f:speed;
        double trim=item.kind==Recording.SONG?shelf.trims[item.index]:0;
        float gain=(float)Math.min(1,Math.pow(10,trim/20));
        worker.post(()->{
            if(id!=generation||decoder==null)return;
            try{
                decoder.setVolume(gain,gain);decoder.start();
                if(rate!=1f)decoder.setPlaybackParams(decoder.getPlaybackParams().setSpeed(rate));
            }catch(RuntimeException failed){ui.post(()->{if(id==generation)error("Playback could not start.");});}
        });
        phase=2;recover=false;canPlay=true;
        ui.removeCallbacks(pausedTimeout);ui.removeCallbacks(tick);ui.postDelayed(tick,280);
        if(!breakNow)shelf.listened(item);publish();
    }
    void pause(boolean transientLoss){
        if(dead)return;
        if(phase==1){canPlay=false;publish();}
        if(phase==2){
            int id=generation;
            worker.post(()->{if(id==generation&&decoder!=null)try{decoder.pause();}catch(RuntimeException ignored){}});
            phase=3;recover=transientLoss;canPlay=false;bookmark();publish();
            ui.removeCallbacks(tick);ui.removeCallbacks(pausedTimeout);ui.postDelayed(pausedTimeout,600000);
        }
        if(!transientLoss)abandon();
    }
    void abandon(){
        if(focused)audio.abandonAudioFocusRequest(focus);
        focused=false;recover=false;
    }
    void bookmark(){
        if(item==null||item.kind==Recording.SONG||breakNow||item.live()||length<1)return;
        int mark=rules.bookmark(position,length,false);
        String key="resume."+item.key;
        if(mark>0)shelf.prefs.edit().putInt(key,mark).apply();
        else shelf.prefs.edit().remove(key).apply();
    }
    int checkpoints;
    final Runnable tick=new Runnable(){
        public void run(){
            if(dead||phase!=2)return;
            if(timer>=0&&remaining()==0){timer=-1;pause(false);return;}
            int id=generation;
            worker.post(()->{
                if(decoder!=null&&id==generation)try{
                    int head=decoder.getCurrentPosition();
                    ui.post(()->{if(id==generation&&phase==2){
                        position=Math.max(0,head);if(++checkpoints%40==0)bookmark();
                    }});
                }catch(RuntimeException ignored){}
            });
            ui.postDelayed(this,410);
        }
    };
    int remaining(){
        if(timer<0)return -1;
        return rules.value(10,Math.max(0,(int)((timer-SystemClock.elapsedRealtime()+999)/1000)),0);
    }
    void sleep(int minutes){timer=minutes>0?SystemClock.elapsedRealtime()+60000L*minutes:-1;}
    void rate(float rate){
        if(phase!=2||item.live()||breakNow||rate<.5f||rate>2f)return;
        int id=generation;
        worker.post(()->{
            if(id!=generation||decoder==null)return;
            try{decoder.setPlaybackParams(decoder.getPlaybackParams().setSpeed(rate));ui.post(()->{if(id==generation){speed=rate;publish();}});}
            catch(RuntimeException ignored){}
        });
    }
    void seek(int target){
        if(dead||phase!=2&&phase!=3||item.live()||length<=0||breakNow)return;
        position=rules.seek(0,length,target);int at=position,id=generation;
        worker.post(()->{if(decoder!=null&&id==generation)try{decoder.seekTo(at,MediaPlayer.SEEK_CLOSEST);}catch(RuntimeException ignored){}});
        publish();
    }
    void ended(){
        if(dead||phase==5||phase==4)return;
        position=length;bookmark();
        if(!breakNow&&station>=0){
            completed=rules.value(12,completed,1,0);
            int k=rules.ident(shelf.prefs.getBoolean("breaks",true),completed,station,6);
            if(k>=0){Recording spot=shelf.ident(station,k);if(spot!=null){open(spot,true);return;}}
        }
        advance(0);
    }
    void advance(int step){
        if(dead||queue.isEmpty())return;
        if(step!=0)bookmark();
        int next=rules.next(queue.size(),index,step,station>=0?1:repeat,shuffle,random.nextInt(10000000));
        if(next<0){
            phase=4;generation++;worker.post(this::releasePlayer);abandon();publish();
            ui.removeCallbacks(pausedTimeout);ui.postDelayed(pausedTimeout,120000);return;
        }
        index=next;open(queue.get(next),false);
    }
    void go(int to){
        if(to<0||to>=queue.size())return;
        bookmark();index=to;open(queue.get(index),false);
    }
    void error(String info){
        if(dead||phase==5)return;
        generation++;phase=5;problem=info;
        ui.removeCallbacks(loadTimeout);ui.removeCallbacks(tick);
        worker.post(this::releasePlayer);abandon();publish();ui.postDelayed(pausedTimeout,120000);
    }
    void display(Surface screen){
        surface=screen;
        worker.post(()->{if(decoder!=null&&screen==surface)try{
            decoder.setSurface(screen!=null&&screen.isValid()?screen:null);
        }catch(RuntimeException ignored){}});
    }
    void releasePlayer(){if(decoder!=null){decoder.release();decoder=null;}}
    void finish(){
        if(dead)return;
        bookmark();generation++;dead=true;phase=0;ui.removeCallbacksAndMessages(null);abandon();
        if(current==this)current=null;
        if(worker!=null)worker.post(this::releasePlayer);
        stopForeground(STOP_FOREGROUND_REMOVE);stopSelf();
    }
    @Override public void onDestroy(){
        if(!dead)finish();
        if(session!=null){session.setActive(false);session.release();}
        try{unregisterReceiver(unplug);}catch(Exception ignored){}
        codec.quitSafely();super.onDestroy();
    }
}
