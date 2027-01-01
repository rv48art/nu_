// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import android.graphics.*;
import android.media.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.io.*;
import java.nio.charset.StandardCharsets;

final class Preview implements AutoCloseable{
    final Files a;
    final File f;
    final Container.Info i;
    MediaPlayer player;
    TextureView movie;
    Surface surface;
    TextView action;
    SeekBar seek;
    Bitmap thumb;
    Reader reader;
    boolean closed,ready,drag;
    Preview(Files ctx,Container.Info info,File source){a=ctx;i=info;f=source;}
    void attach(){
        try{
            if(i.kind==1){
                thumb=Media.image(f,true);
                ImageView img=new ImageView(a);
                img.setBackgroundColor(0xff141414);img.setScaleType(ImageView.ScaleType.FIT_CENTER);img.setImageBitmap(thumb);
                img.setContentDescription("Picture preview");
                a.body.addView(img,a.lp(-1,195));a.gap(18);
            }else if((i.kind==2&&Media.AUDIO.contains(i.ext))||(i.kind==3&&Media.VIDEO.contains(i.ext))){
                if(i.kind==3){
                    movie=new TextureView(a);
                    movie.setSurfaceTextureListener(new TextureView.SurfaceTextureListener(){
                        public void onSurfaceTextureAvailable(SurfaceTexture t,int w,int h){
                            if(closed)return;
                            surface=new Surface(t);
                            if(player!=null)player.setSurface(surface);
                        }
                        public void onSurfaceTextureUpdated(SurfaceTexture t){}
                        public void onSurfaceTextureSizeChanged(SurfaceTexture t,int w,int h){fit();}
                        public boolean onSurfaceTextureDestroyed(SurfaceTexture t){detachSurface();return true;}
                    });
                    a.body.addView(movie,a.lp(-1,184));a.gap(8);
                }
                LinearLayout row=a.row();
                action=a.button("Play",false,this::play);
                row.addView(action,a.lp(86,-2));seek=new SeekBar(a);
                seek.setEnabled(false);seek.setContentDescription("Playback position");
                seek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
                    public void onStartTrackingTouch(SeekBar s){drag=true;}
                    public void onStopTrackingTouch(SeekBar s){drag=false;if(ready&&player!=null)player.seekTo(s.getProgress());}
                    public void onProgressChanged(SeekBar s,int progress,boolean user){}
                });
                row.addView(seek,a.flex());a.add(row);a.gap(18);
            }else{
                reader=new Reader(a,f,i.ext);reader.open();
            }
        }catch(IOException|RuntimeException|OutOfMemoryError error){a.note("Preview unavailable. The original can still be saved.");a.gap(12);}
    }
    void fit(){
        if(player==null||movie==null||movie.getWidth()==0||movie.getHeight()==0)return;
        float w=movie.getWidth(),h=movie.getHeight(),vw=player.getVideoWidth(),vh=player.getVideoHeight();
        if(vw<=0||vh<=0)return;
        float s=Math.min(w/vw,h/vh);
        Matrix matrix=new Matrix();matrix.setScale(s*vw/w,s*vh/h,w/2,h/2);movie.setTransform(matrix);
    }
    void play(){
        if(closed)return;
        if(player!=null){
            if(!ready)return;
            if(player.isPlaying())pause();
            else{player.start();action.setText("Pause");refresh();}
            return;
        }
        try(FileInputStream stream=new FileInputStream(f)){
            action.setText("Wait");
            player=new MediaPlayer();
            player.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build());
            player.setDataSource(stream.getFD());
            if(surface!=null)player.setSurface(surface);
            player.setOnVideoSizeChangedListener((p,w,h)->fit());
            player.setOnPreparedListener(p->{
                if(closed||p!=player)return;
                ready=true;seek.setEnabled(true);seek.setMax(Math.max(0,p.getDuration()));fit();
                if(!a.hasWindowFocus()){action.setText("Play");return;}
                p.start();action.setText("Pause");refresh();
            });
            player.setOnErrorListener((p,what,extra)->{failed();return true;});
            player.setOnCompletionListener(p->{if(!closed&&player==p){action.setText("Play");seek.setProgress(0);}});
            player.prepareAsync();
        }catch(IOException|RuntimeException e){failed();}
    }
    final Runnable tick=this::refresh;
    void refresh(){
        action.removeCallbacks(tick);
        if(!closed&&ready&&player!=null&&player.isPlaying()){
            if(!drag)seek.setProgress(player.getCurrentPosition());
            action.postDelayed(tick,250);
        }
    }
    void failed(){
        ready=false;
        if(player!=null){player.release();player=null;}
        if(!closed){action.setText("Play");a.toast("Preview unavailable for this format.");}
    }
    void pause(){
        if(ready&&player!=null&&player.isPlaying()){player.pause();action.setText("Play");}
    }
    void detachSurface(){if(player!=null)player.setSurface(null);if(surface!=null){surface.release();surface=null;}}
    public void close(){
        closed=true;ready=false;
        if(action!=null)action.removeCallbacks(tick);
        if(player!=null){player.release();player=null;}
        if(reader!=null){reader.close();reader=null;}
        detachSurface();thumb=null;
    }
}
