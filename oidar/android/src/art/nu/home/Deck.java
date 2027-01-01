// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.res.ColorStateList;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import static android.view.Gravity.*;
import static art.nu.home.OidarUi.*;

/** Window-owned video surface. The audio session remains with PlayerService. */
final class Deck {
    final Oidar h;
    FrameLayout film;
    TextureView stream;
    Surface texture;
    PlayerService mounted;
    String key="",mode="";
    boolean full,drag;
    TextView elapsed,total,status,speed,sleep;
    SeekBar meter;
    OidarUi.Mark toggle;
    LinearLayout dock;
    View switcher;
    Deck(Oidar app){h=app;}
    boolean playing(PlayerService p){return p.phase==2||p.phase==1&&p.canPlay;}
    boolean video(PlayerService p){return p.item.video||p.width>0&&p.height>0;}
    void clear(){
        h.ui.removeCallbacks(fade);detach();film=null;stream=null;elapsed=total=status=speed=sleep=null;meter=null;
        toggle=null;dock=null;switcher=null;key="";mode="";drag=full=false;
        h.root.setBackgroundColor(INK);h.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if(Build.VERSION.SDK_INT>=30){
            WindowInsetsController c=h.getWindow().getInsetsController();
            if(c!=null)c.show(WindowInsets.Type.systemBars());
        }else h.getWindow().getDecorView().setSystemUiVisibility(0);
    }
    void attach(){
        if(stream==null||!stream.isAvailable()||!h.visible)return;
        PlayerService p=h.current();
        if(p==null)return;
        if(texture!=null&&mounted==p)return;
        detach();SurfaceTexture handle=stream.getSurfaceTexture();
        if(handle==null)return;
        texture=new Surface(handle);mounted=p;p.display(texture);
    }
    void detach(){
        if(mounted!=null&&!mounted.dead&&mounted.surface==texture)mounted.display(null);
        mounted=null;
        if(texture!=null){texture.release();texture=null;}
    }
    void mount(int height){
        film=new FrameLayout(h);film.setBackgroundColor(Color.BLACK);
        stream=new TextureView(h);
        stream.setSurfaceTextureListener(new TextureView.SurfaceTextureListener(){
            public void onSurfaceTextureAvailable(SurfaceTexture pixel,int w,int h){if(stream!=null&&stream.getSurfaceTexture()==pixel){attach();size();}}
            public void onSurfaceTextureSizeChanged(SurfaceTexture pixel,int w,int h){size();}
            public boolean onSurfaceTextureDestroyed(SurfaceTexture pixel){
                if(stream!=null&&stream.getSurfaceTexture()==pixel)detach();return true;
            }
            public void onSurfaceTextureUpdated(SurfaceTexture pixel){}
        });
        film.addView(stream,new FrameLayout.LayoutParams(ALL,ALL,CENTER));
        film.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->size());
        if(full){
            h.area.removeAllViews();h.area.addView(film,new FrameLayout.LayoutParams(ALL,ALL,CENTER));
            film.setContentDescription("Tap to show player controls");
            film.setOnClickListener(v->{if(dock!=null){dock.setVisibility(dock.getVisibility()==View.VISIBLE?View.INVISIBLE:View.VISIBLE);showOverlay();}});
        }else{
            h.body.addView(film,h.lp(ALL,height));
            film.setContentDescription("View full screen");
            film.setOnClickListener(v->open(true));
        }
    }
    void size(){
        PlayerService p=h.current();if(p==null||film==null||stream==null||p.width==0||p.height==0)return;
        int w=film.getWidth(),height=film.getHeight();if(w==0||height==0)return;
        double scale=Math.min((double)w/p.width,(double)height/p.height);
        int targetW=Math.max(1,(int)Math.round(p.width*scale)),targetH=Math.max(1,(int)Math.round(p.height*scale));
        ViewGroup.LayoutParams lp=stream.getLayoutParams();
        if(lp.width!=targetW||lp.height!=targetH)stream.setLayoutParams(new FrameLayout.LayoutParams(targetW,targetH,CENTER));
    }
    void open(boolean edge){
        PlayerService p=h.current();
        if(PlayerService.pending!=null){
            h.screen("now","Opening",h::leaveDeck,()->open(false));key="pending";
            h.body.setGravity(CENTER);h.body.addView(h.glyph("logo",54,GOLD),h.lp(64,64));h.gap(12);h.body.addView(h.title("Getting ready…",21));
            return;
        }
        if(p==null){h.leaveDeck();return;}
        boolean wide=edge&&video(p);
        h.screen(wide?"fullscreen":"now","Now playing",wide?()->open(false):h::leaveDeck,()->open(wide));
        key=identity(p);full=wide;
        Recording item=p.item;
        if(full){
            h.bar.setVisibility(View.GONE);h.root.setBackgroundColor(Color.BLACK);
            if(Build.VERSION.SDK_INT>=30){
                WindowInsetsController c=h.getWindow().getInsetsController();
                if(c!=null){c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);c.hide(WindowInsets.Type.systemBars());}
            }else h.getWindow().getDecorView().setSystemUiVisibility(5894);
            mount(0);overlay(p);tick();return;
        }
        h.root.setBackgroundColor(INK);
        h.bar.addView(h.icon("queue","Play queue",22,FG,0,this::queue),h.lp(46,45));
        h.bar.addView(h.icon("dots","Playback options",21,FG,0,this::options),h.lp(44,45));
        int span=h.width()-2*h.side;
        if(video(p)){
            int height=Math.max(150,Math.min(span*9/16,Math.max(165,h.height()/2-35)));
            mount(height);
        }else{
            int cover=Math.max(140,Math.min(Math.min(span-4,400),Math.round(h.height()*.39f)));
            LinearLayout art=h.col();art.setGravity(CENTER);
            art.addView(h.art(item.art,cover,22,h.iconFor(item)),h.lp(cover,cover));h.add(art);
        }
        h.gap(21);
        LinearLayout row=h.row();LinearLayout description=h.col();
        if(p.station>=0&&!p.breakNow){
            h.full(description,h.tag("RV48  /  "+p.shelf.stations.get(p.station).title,GOLD));h.space(description,8);
        }
        h.full(description,h.trim(h.title(item.title,23),3));h.space(description,6);
        h.full(description,h.trim(h.text(item.by,14,MID,false),2));h.grow(row,description);
        if(item.kind==Recording.SONG||h.shelf.added.contains(item)){
            boolean loved=h.shelf.starred.contains(item.key);
            h.space(row,8);row.addView(h.icon(loved?"saved":"favourite",loved?"Remove favourite":"Add favourite",23,loved?GOLD:FG,ALT,
                ()->{h.shelf.star(item);open(false);}),h.lp(46,46));
        }
        if(video(p)){h.space(row,8);row.addView(h.icon("fullscreen","Full screen",23,FG,ALT,()->open(true)),h.lp(46,46));}
        h.add(row);h.gap(9);progress(h.body,p);h.gap(5);
        h.add(controls(p));h.gap(14);
        if(!item.live()&&!p.breakNow){
            LinearLayout speeds=h.row();
            speed=h.pill("Speed",false,this::speeds);sleep=h.pill("Sleep",false,this::timer);
            h.grow(speeds,speed);h.space(speeds,11);h.grow(speeds,sleep);h.add(speeds);
        }else{sleep=h.pill("Sleep timer",false,this::timer);h.add(sleep);}
        h.gap(12);h.pair("Queue",this::queue,"Stop playback",()->{p.command(3);h.leaveDeck();});tick();
    }
    String identity(PlayerService p){return p.item.key+"/"+p.generation+"/"+video(p)+"/"+System.identityHashCode(p);}
    void tick(){
        PlayerService p=h.current();
        if(PlayerService.pending!=null)return;
        if(p==null){h.leaveDeck();return;}
        if(!identity(p).equals(key)){open(full);return;}
        if(video(p)&&p.phase==2)h.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else h.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if(film!=null){attach();size();}
        if(toggle!=null){
            String label=playing(p)?"Pause":(p.phase==5?"Retry":"Play");
            if(!label.equals(mode)){
                mode=label;toggle.kind=playing(p)?"pause":"play";toggle.setContentDescription(label);toggle.invalidate();
            }
        }
        if(status!=null)status.setText(p.status());
        if(speed!=null)speed.setText((p.speed==1?"1":String.valueOf(p.speed))+"× speed");
        if(sleep!=null)sleep.setText(p.timer<0?"Sleep timer":"Sleep "+OidarRules.clock(p.remaining()));
        if(meter==null)return;
        boolean can=!p.item.live()&&!p.breakNow&&p.length>0&&(p.phase==2||p.phase==3);
        meter.setEnabled(can);
        if(!drag){
            int fraction=h.rules.fraction(p.position,p.length,p.item.live());
            meter.setProgress(Math.max(0,fraction));meter.setSecondaryProgress(Math.max(0,p.buffer*10));
            elapsed.setText(OidarRules.clock(p.position/1000));
        }
        total.setText(p.item.live()?"LIVE":p.length<=0?"–:––":OidarRules.clock(p.length/1000));
    }
    void progress(LinearLayout view,PlayerService p){
        meter=new SeekBar(h);meter.setMax(1000);meter.setContentDescription("Playback position");
        meter.setProgressTintList(ColorStateList.valueOf(GOLD));meter.setThumbTintList(ColorStateList.valueOf(GOLD));
        meter.setProgressBackgroundTintList(ColorStateList.valueOf(LINE));meter.setSecondaryProgressTintList(ColorStateList.valueOf(0xff565659));
        meter.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
            public void onStartTrackingTouch(SeekBar bar){drag=true;h.ui.removeCallbacks(fade);}
            public void onProgressChanged(SeekBar bar,int v,boolean user){
                if(!user||elapsed==null)return;
                int ms=(int)((long)p.length*v/1000);elapsed.setText(OidarRules.clock(ms/1000));
                if(!drag)p.seek(ms);
            }
            public void onStopTrackingTouch(SeekBar bar){
                drag=false;p.seek((int)((long)p.length*bar.getProgress()/1000));showOverlay();
            }
        });
        if(!p.item.live())view.addView(meter,h.lp(ALL,41));
        else h.space(view,9);
        LinearLayout labels=h.row();elapsed=h.text("0:00",12,MID,false);total=h.text("–:––",12,MID,false);
        status=h.text(p.status(),13,p.phase==5?GOLD:MID,false);status.setGravity(CENTER);h.pad(status,6,0);
        labels.addView(elapsed);h.grow(labels,status);labels.addView(total);h.full(view,labels);
    }
    LinearLayout controls(PlayerService p){
        LinearLayout buttons=h.row();buttons.setGravity(CENTER);
        boolean small=h.width()<365||full;
        int size=small?55:66;
        if(!full)h.grow(buttons,skip(p,false));
        else h.grow(buttons,h.icon("stop","Stop",21,FG,0,()->{p.command(3);h.leaveDeck();}));
        h.grow(buttons,h.icon("prev","Previous track",24,FG,0,()->p.advance(-1)));
        toggle=(OidarUi.Mark)h.icon(playing(p)?"pause":"play",playing(p)?"Pause":"Play",27,INK,GOLD,()->{p.command(0);tick();showOverlay();});
        buttons.addView(toggle,h.lp(size,size));
        h.grow(buttons,h.icon("next","Next track",24,FG,0,()->p.advance(1)));
        if(!full)h.grow(buttons,skip(p,true));
        else h.grow(buttons,h.icon("fullscreen","Exit full screen",24,FG,0,()->open(false)));
        for(int i=0;i<buttons.getChildCount();i++){View v=buttons.getChildAt(i);v.setMinimumHeight(h.dp(48));if(v!=toggle)v.getLayoutParams().height=h.dp(52);}
        buttons.setMinimumHeight(h.dp(size+12));return buttons;
    }
    View skip(PlayerService p,boolean forward){
        int by=h.rules.skip(video(p),p.item.kind==Recording.EPISODE,!p.breakNow&&!p.item.live(),forward);
        if(by==0)return new Space(h);
        int secs=Math.abs(by/1000);
        TextView t=h.text((forward?"+":"−")+secs,15,FG,true);t.setGravity(CENTER);
        h.click(t,(forward?"Forward ":"Back ")+secs+" seconds",0,28,0,()->p.seek(h.rules.seek(p.position,p.length,by)));
        return t;
    }
    final Runnable fade=this::hideOverlay;
    void hideOverlay(){if(dock!=null&&h.current()!=null&&h.current().phase==2&&!drag)dock.setVisibility(View.INVISIBLE);};
    void showOverlay(){
        h.ui.removeCallbacks(fade);if(dock!=null)h.ui.postDelayed(fade,4300);
    }
    void overlay(PlayerService p){
        dock=h.col();dock.setBackgroundColor(0xa9000000);h.pad(dock,Math.max(18,(h.width()-520)/2),8);
        h.full(dock,h.trim(h.title(p.item.title,16),1));progress(dock,p);
        h.full(dock,controls(p));h.area.addView(dock,new FrameLayout.LayoutParams(ALL,AUTO,BOTTOM|CENTER_HORIZONTAL));showOverlay();
    }
    void queue(){
        PlayerService p=h.current();if(p==null){h.leaveDeck();return;}
        h.screen("queue","Play queue",()->open(false),this::queue);
        h.add(h.tag((p.index+1)+" of "+p.queue.size(),GOLD));h.gap(12);
        h.pair(p.shuffle?"Shuffle on":"Shuffle off",()->{shuffle(p);queue();},p.station>=0?"Station loop":"Repeat "+repeating(p),()->{repeat(p);queue();});
        h.gap(15);queuePage(p,p.index/40*40);
    }
    void queuePage(PlayerService p,int offset){
        if(offset>0){h.add(h.pill("Previous 40",false,()->jumpQueue(p,offset-40)));h.gap(10);}
        for(int i=offset;i<Math.min(p.queue.size(),offset+40);i++){
            int next=i;Recording r=p.queue.get(i);
            LinearLayout b=h.row();h.pad(b,2,7);
            b.addView(h.art(r.art,46,8,h.iconFor(r)),h.lp(46,46));h.space(b,12);
            LinearLayout info=h.col();h.full(info,h.trim(h.text(r.title,15,next==p.index?GOLD:FG,true),2));
            h.space(info,3);h.full(info,h.trim(h.text((next+1)+"  /  "+r.by,13,MID,false),1));h.grow(b,info);
            b.addView(h.glyph("play",17,next==p.index?GOLD:MID),h.lp(31,40));
            h.click(b,"Play "+r.title,0,14,0,()->{if(h.current()==p)p.go(next);open(false);});h.add(b);
        }
        if(offset+40<p.queue.size()){h.gap(10);h.add(h.pill("Next page",false,()->jumpQueue(p,offset+40)));}
    }
    void jumpQueue(PlayerService p,int at){
        if(h.current()!=p){h.leaveDeck();return;}
        h.screen("queue","Play queue",()->open(false),()->jumpQueue(p,at));queuePage(p,at);
    }
    void shuffle(PlayerService p){
        p.shuffle=!p.shuffle;p.shelf.prefs.edit().putBoolean("shuffle",p.shuffle).apply();
    }
    String repeating(PlayerService p){return p.repeat==0?"off":p.repeat==1?"all":"one";}
    void repeat(PlayerService p){
        if(p.station>=0){h.note("Stations repeat automatically.");return;}
        p.repeat=(p.repeat+1)%3;p.shelf.prefs.edit().putInt("repeat",p.repeat).apply();
    }
    AlertDialog.Builder choose(String title){return new AlertDialog.Builder(h).setTitle(title);}
    void options(){
        PlayerService p=h.current();if(p==null)return;
        String[] parts={p.shuffle?"Shuffle on":"Shuffle off",p.station>=0?"Station loop":"Repeat "+repeating(p),"Sleep timer","Playback speed","Stop"};
        choose("Playback").setItems(parts,(d,i)->{
            if(h.current()!=p)return;
            if(i==0){shuffle(p);h.note(p.shuffle?"Shuffle on":"Shuffle off");}
            if(i==1){repeat(p);if(p.station<0)h.note("Repeat "+repeating(p));}
            if(i==2)timer();if(i==3)speeds();if(i==4){p.command(3);h.leaveDeck();}
        }).show();
    }
    void timer(){
        PlayerService p=h.current();if(p==null)return;
        int[] minutes={0,5,10,15,20,30,45,60,90};
        choose("Sleep timer").setItems(new String[]{"Off","5 minutes","10 minutes","15 minutes","20 minutes","30 minutes","45 minutes","1 hour","90 minutes"},
            (d,i)->{if(p==h.current()){p.sleep(minutes[i]);tick();}}).show();
    }
    void speeds(){
        PlayerService p=h.current();if(p==null)return;
        if(p.phase!=2||p.item.live()||p.breakNow){h.note("Change the speed while a recording is playing.");return;}
        float[] values={.5f,.75f,1f,1.25f,1.5f,1.75f,2f};
        choose("Playback speed").setItems(new String[]{"0.5×","0.75×","1×","1.25×","1.5×","1.75×","2×"},(d,i)->{
            if(p==h.current())p.rate(values[i]);
        }).show();
    }
}
