// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.content.res.AssetFileDescriptor;
import android.media.*;
import android.media.session.*;
import android.net.Uri;
import android.os.*;
import android.view.KeyEvent;
import android.widget.Toast;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import static android.media.session.PlaybackState.*;

/** Temporary queue from the system picker. The non-exported service never
 * downloads a playlist, requests library access or persists a URI. */
public final class Playback extends Service {
    static final int NOTICE=488;
    static final String CHANNEL="nu.music",LOAD="art.nu.home.QUEUE",SHOW="art.nu.home.PLAYER";
    static Playback active;
    static final int LIMIT=48;
    final Handler main=new Handler(Looper.getMainLooper());
    final ExecutorService io=Executors.newSingleThreadExecutor();
    final List<Uri> tracks=new ArrayList<>();
    final AudioAttributes music=new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
        .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build();
    AudioFocusRequest focus;
    AudioManager audio;
    MediaSession session;
    MediaPlayer player;
    int index,serial;
    boolean ready,playing,want,focused,resume,dead;
    String title="Starting music";
    final Runnable pausedTimeout=()->{if(!playing)finish(null);};
    final Runnable loadTimeout=()->{if(!ready)finish("This track took too long to open.");};
    final BroadcastReceiver unplug=new BroadcastReceiver(){
        @Override public void onReceive(Context c,Intent i){
            if(AudioManager.ACTION_AUDIO_BECOMING_NOISY.equals(i.getAction()))pause(false);
        }
    };
    public IBinder onBind(Intent i){return null;}
    @Override public void onCreate(){
        super.onCreate();
        audio=getSystemService(AudioManager.class);
        NotificationChannel n=new NotificationChannel(CHANNEL,"Music playback",NotificationManager.IMPORTANCE_LOW);
        n.setSound(null,null);n.setShowBadge(false);
        getSystemService(NotificationManager.class).createNotificationChannel(n);
        focus=new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(music)
            .setWillPauseWhenDucked(true).setOnAudioFocusChangeListener(change->{
                if(dead)return;
                if(change==AudioManager.AUDIOFOCUS_GAIN){focused=true;if(resume)play();}
                else if(change==AudioManager.AUDIOFOCUS_LOSS){focused=false;pause(false);}
                else if(playing){pause(true);}
            },main).build();
        session=new MediaSession(this,"nu_ Home music");
        session.setCallback(new MediaSession.Callback(){
            @Override public void onPlay(){play();}
            @Override public void onStop(){finish(null);}
            @Override public void onPause(){pause(false);}
            @Override public void onSkipToPrevious(){step(-1);}
            @Override public void onSkipToNext(){step(1);}
            @Override public void onSeekTo(long ms){seek(ms);}
        },main);
        IntentFilter filter=new IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY);
        if(Build.VERSION.SDK_INT>=33)registerReceiver(unplug,filter,Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(unplug,filter);
        active=this;
    }
    PendingIntent operation(String action){
        return PendingIntent.getService(this,0,new Intent(this,Playback.class).setAction(action),
            PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
    }
    Notification card(){
        PendingIntent show=PendingIntent.getActivity(this,0,new Intent(this,Home.class).setAction(SHOW),
            PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        boolean run=playing||!ready&&want;
        return new Notification.Builder(this,CHANNEL).setVisibility(Notification.VISIBILITY_PRIVATE)
            .setContentTitle(title).setContentText(!ready?"Preparing":playing?"Playing":"Paused")
            .setSmallIcon(android.R.drawable.ic_media_play).setContentIntent(show).setOnlyAlertOnce(true)
            .setOngoing(playing).setDeleteIntent(operation("stop")).setShowWhen(false)
            .setStyle(new Notification.MediaStyle().setMediaSession(session.getSessionToken()).setShowActionsInCompactView(0,1,2))
            .addAction(android.R.drawable.ic_media_previous,"Previous",operation("previous"))
            .addAction(run?android.R.drawable.ic_media_pause:android.R.drawable.ic_media_play,run?"Pause":"Play",operation(run?"pause":"resume"))
            .addAction(android.R.drawable.ic_media_next,"Next",operation("next"))
            .addAction(android.R.drawable.ic_menu_close_clear_cancel,"Stop",operation("stop")).build();
    }
    @Override public int onStartCommand(Intent intent,int flags,int startId){
        if(dead){stopSelf();return START_NOT_STICKY;}
        if(intent==null){finish(null);return START_NOT_STICKY;}
        String action=intent.getAction();
        try{
            if(LOAD.equals(action)){
                want=true;
                startForeground(NOTICE,card());
                ClipData list=intent.getClipData();
                if(list==null||list.getItemCount()==0||list.getItemCount()>LIMIT)throw new IOException();
                tracks.clear();
                for(int i=0;i<list.getItemCount();i++){
                    Uri u=list.getItemAt(i).getUri();
                    if(u==null||!"content".equals(u.getScheme())||u.getAuthority()==null)throw new IOException();
                    tracks.add(u);
                }
                session.setActive(true);load(0);
            }else if(tracks.isEmpty())finish(null);
            else command(action);
        }catch(Exception e){finish("Unable to start music. Choose an audio file.");}
        return START_NOT_STICKY;
    }
    void command(String action){
        if(dead||action==null)return;
        switch(action){
            case "resume":case "play":play();break;
            case "pause":pause(false);break;
            case "stop":finish(null);break;
            case "next":step(1);break;
            case "previous":step(-1);break;
        }
    }
    void step(int direction){
        if(tracks.isEmpty()||dead)return;
        if(direction<0&&position()>3000){seek(0);return;}
        load((index+direction+tracks.size())%tracks.size());
    }
    void load(int num){
        discard();
        index=num;want=true;resume=false;
        title="Track "+(index+1)+" of "+tracks.size();
        final Uri uri=tracks.get(index);
        final int request=serial;
        update();
        main.removeCallbacks(pausedTimeout);
        main.postDelayed(loadTimeout,18000);
        io.execute(()->{
            MediaPlayer m=null;
            try(AssetFileDescriptor f=getContentResolver().openAssetFileDescriptor(uri,"r")){
                if(f==null)throw new IOException();
                String type=getContentResolver().getType(uri);
                if(type!=null&&!type.startsWith("audio/")&&!"application/ogg".equals(type))throw new IOException();
                m=new MediaPlayer();
                m.setAudioAttributes(music);m.setDataSource(f);
                MediaPlayer loaded=m;
                main.post(()->{
                    if(dead||serial!=request){loaded.release();return;}
                    player=loaded;
                    try{
                        player.setOnErrorListener((bad,a,b)->{if(bad==player)finish("Cannot decode this track.");return true;});
                        player.setOnPreparedListener(done->{
                            if(done!=player||dead)return;
                            main.removeCallbacks(loadTimeout);ready=true;
                            if(want)play();else update();
                        });
                        player.setOnCompletionListener(done->{
                            if(done!=player||dead)return;
                            if(index+1<tracks.size())load(index+1);else finish(null);
                        });
                        player.prepareAsync();
                    }catch(RuntimeException e){finish("Cannot prepare this track.");}
                });
                m=null;
            }catch(Exception e){
                if(m!=null)m.release();
                main.post(()->{if(!dead&&serial==request)finish("Cannot open this audio file.");});
            }
        });
    }
    int duration(){try{return ready?Math.max(0,player.getDuration()):0;}catch(Exception e){return 0;}}
    int position(){try{return ready?Math.max(0,player.getCurrentPosition()):0;}catch(Exception e){return 0;}}
    void seek(long ms){
        if(!ready||dead)return;
        try{player.seekTo(Math.min(Math.max(0L,ms),duration()),MediaPlayer.SEEK_CLOSEST);update();}
        catch(RuntimeException ignored){}
    }
    void update(){
        if(dead)return;
        int state=ready?(playing?STATE_PLAYING:STATE_PAUSED):STATE_BUFFERING;
        long actions=ACTION_PLAY|ACTION_PAUSE|ACTION_PLAY_PAUSE|ACTION_STOP|ACTION_SEEK_TO|ACTION_SKIP_TO_NEXT|ACTION_SKIP_TO_PREVIOUS;
        session.setPlaybackState(new PlaybackState.Builder().setState(state,position(),playing?1:0).setActions(actions).build());
        session.setMetadata(new MediaMetadata.Builder().putString(MediaMetadata.METADATA_KEY_TITLE,title)
            .putLong(MediaMetadata.METADATA_KEY_DURATION,duration()).build());
        getSystemService(NotificationManager.class).notify(NOTICE,card());
    }
    void play(){
        if(dead)return;
        want=true;resume=false;main.removeCallbacks(pausedTimeout);
        if(!ready||playing)return;
        try{
            if(!focused)focused=audio.requestAudioFocus(focus)==AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
            if(!focused){pause(false);Toast.makeText(this,"Audio is in use.",Toast.LENGTH_SHORT).show();return;}
            player.start();playing=true;update();
        }catch(RuntimeException e){finish("Playback unavailable.");}
    }
    void pause(boolean temporary){
        if(dead)return;
        resume=temporary&&playing;want=false;
        try{if(ready&&playing)player.pause();}catch(RuntimeException e){finish(null);return;}
        playing=false;
        if(!temporary)abandon();
        main.removeCallbacks(pausedTimeout);main.postDelayed(pausedTimeout,180000);
        update();
    }
    void abandon(){
        if(focused)try{audio.abandonAudioFocusRequest(focus);}catch(RuntimeException ignored){}
        focused=false;
    }
    void discard(){
        serial++;main.removeCallbacks(loadTimeout);playing=ready=false;
        if(player!=null){MediaPlayer p=player;player=null;p.release();}
    }
    void finish(String reason){
        if(dead)return;
        dead=true;if(active==this)active=null;
        if(reason!=null)Toast.makeText(this,reason,Toast.LENGTH_SHORT).show();
        discard();abandon();
        session.setActive(false);
        stopForeground(STOP_FOREGROUND_REMOVE);stopSelf();
    }
    @Override public void onTaskRemoved(Intent i){finish(null);}
    @Override public void onDestroy(){
        dead=true;if(active==this)active=null;
        discard();abandon();io.shutdownNow();
        main.removeCallbacks(pausedTimeout);
        try{unregisterReceiver(unplug);}catch(IllegalArgumentException ignored){}
        session.release();tracks.clear();super.onDestroy();
    }
}
