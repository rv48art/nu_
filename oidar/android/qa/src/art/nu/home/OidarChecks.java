// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.media.*;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.function.*;
import java.io.*;

public final class OidarChecks extends Instrumentation {
    Oidar h;RecordShelf shelf;OidarRules rules;
    int count;String suite;Uri generated;boolean emulator;
    void say(String words){Bundle r=new Bundle();r.putString("stream",words+"\n");sendStatus(1,r);}
    void check(boolean yes,String reason){if(!yes)throw new AssertionError(reason);count++;}
    void ui(Runnable r){
        AtomicReference<Throwable> fail=new AtomicReference<>();
        runOnMainSync(()->{try{r.run();}catch(Throwable e){fail.set(e);}});
        if(fail.get()!=null)throw new AssertionError("UI",fail.get());
    }
    boolean is(BooleanSupplier ok){AtomicBoolean pass=new AtomicBoolean();ui(()->pass.set(ok.getAsBoolean()));return pass.get();}
    void waitFor(BooleanSupplier ok,int seconds,String what){
        long end=SystemClock.elapsedRealtime()+seconds*1000L;
        while(SystemClock.elapsedRealtime()<end){
            if(is(ok)){count++;return;}SystemClock.sleep(105);
        }
        throw new AssertionError("Timeout "+what+(h==null?"":" on "+h.page+(h.current()==null?"":" · "+h.current().status()+" "+h.current().position)));
    }
    View find(View view,String label){
        if(label.contentEquals(String.valueOf(view.getContentDescription()))||view instanceof TextView&&label.contentEquals(((TextView)view).getText()))return view;
        if(view instanceof ViewGroup){
            ViewGroup group=(ViewGroup)view;
            for(int i=0;i<group.getChildCount();i++){View v=find(group.getChildAt(i),label);if(v!=null)return v;}
        }
        return null;
    }
    void tap(String what){
        ui(()->{
            View target=find(h.root,what);check(target!=null,"Missing "+what);
            while(!target.isClickable()&&target.getParent() instanceof View)target=(View)target.getParent();
            check(target.performClick(),"Could not click "+what);
        });waitForIdleSync();
    }
    void snap(String name)throws IOException{
        waitForIdleSync();SystemClock.sleep(570);AtomicReference<Bitmap> frame=new AtomicReference<>();
        ui(()->{
            check(!h.isDestroyed()&&h.root.getWidth()>0&&h.root.getHeight()>0&&h.visible,"Own window visible");
            Bitmap image=Bitmap.createBitmap(h.root.getWidth(),h.root.getHeight(),Bitmap.Config.ARGB_8888);
            h.root.draw(new Canvas(image));
            if(h.deck.stream!=null&&h.deck.stream.isAvailable()){
                Bitmap film=h.deck.stream.getBitmap();
                if(film!=null){
                    int[] pos=new int[2],base=new int[2];
                    h.deck.stream.getLocationInWindow(pos);h.root.getLocationInWindow(base);
                    new Canvas(image).drawBitmap(film,pos[0]-base[0],pos[1]-base[1],null);film.recycle();
                }
            }
            frame.set(image);
        });
        File dir=h.getExternalFilesDir("proof");check(dir!=null&&(dir.isDirectory()||dir.mkdirs()),"No proof folder");
        Bitmap bitmap=frame.get();
        try(FileOutputStream file=new FileOutputStream(new File(dir,name+".png"))){check(bitmap.compress(Bitmap.CompressFormat.PNG,100,file),"PNG");}
        finally{bitmap.recycle();}
        say("Captured "+name);
    }
    int prepare(Recording row)throws Exception{
        MediaPlayer player=new MediaPlayer();
        try{shelf.source(player,row);player.prepare();return player.getDuration();}
        finally{player.release();}
    }
    void catalog()throws Exception{
        check(shelf.stations.size()==23&&shelf.albums.size()==76&&shelf.songs.size()==787,"RV48 catalogue");
        int tv=0,shows=0;
        for(Recording r:shelf.directory){
            check(OidarRules.valid(r.url)&&!r.title.isEmpty()&&!r.by.isEmpty(),"Built-in source");
            if(r.kind==Recording.TV&&r.video)tv++;
            if(r.kind==Recording.FEED&&r.collection())shows++;
        }
        check(tv==0&&shows==11&&shelf.directory.size()==shows,"Only podcast defaults");
        say("No bundled TV or web radio links. "+shows+" podcasts.");
        check(shelf.starter.size()==24,"Starter set");
        int ready=shelf.ready(shelf.songs).size();
        say("Original player available "+(shelf.companion!=null)+". Ready "+ready+"/787, starter 24.");
        check(ready>=24,"Library ready");
        if(shelf.companion!=null)check(ready>=369,"Companion supplies tracks");
        Set<String> artwork=new HashSet<>();
        for(Recording row:shelf.songs){
            check(!row.title.isEmpty()&&row.art.startsWith("art/")&&row.seconds>0,"Metadata "+row.index);
            artwork.add(row.art);
        }
        for(RecordShelf.SetList set:shelf.albums)artwork.add(set.cover);
        check(artwork.size()>100,"Artwork index");
        for(int i=0;i<23;i++){
            check(!shelf.ready(shelf.stations.get(i).songs).isEmpty(),"At least one playable track");
            for(int j=0;j<6;j++){
                Recording ident=shelf.ident(i,j);check(ident!=null&&ident.kind==Recording.BREAK,"Station ident");
            }
        }
        int first=shelf.starter.iterator().next();
        check(prepare(shelf.songs.get(first))>1000,"Built-in audio prepared");
        check(prepare(shelf.ident(0,0))>0,"Ident prepared");
        if(shelf.companion!=null){
            boolean reached=false;
            for(Recording row:shelf.songs)if(shelf.volumes[row.index]==0&&!shelf.starter.contains(row.index)){
                check(prepare(row)>1000,"Original companion data verified and prepared");reached=true;break;
            }
            check(reached,"Companion read");
        }
        check(rules.titles[0].equals("Listen")&&rules.titles[4].equals("TV"),"nu_ tabs");
        PackageManager pm=getTargetContext().getPackageManager();
        PackageInfo own=pm.getPackageInfo("art.nu.oidar",PackageManager.GET_PERMISSIONS|PackageManager.GET_ACTIVITIES|PackageManager.GET_SERVICES);
        check(Arrays.equals(own.requestedPermissions,new String[]{"android.permission.INTERNET","android.permission.FOREGROUND_SERVICE",
            "android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK","android.permission.WAKE_LOCK"}),"Permission list");
        check(own.services.length==1&&!own.services[0].exported,"Private playback");
        boolean entry=false;for(ActivityInfo item:own.activities)if(item.name.endsWith(".OidarRequest")){
            check("art.nu.home.permission.OIDAR".equals(item.permission),"Signed control");entry=true;
        }
        check(entry,"Assistant control");
        say("PASS  Catalogue, 23 playable stations, 138 idents, checked media preparation without starting audio, restricted control and permissions.");
    }
    void feeds()throws Exception{
        Recording feed=Recording.bookmark(2,"Talk","https://example.org/shows/series.xml");
        String rss="<rss xmlns:itunes=\"http://www.itunes.com/dtds/podcast-1.0.dtd\"><channel>"+
            "<item><title><![CDATA[Day & Night]]></title><itunes:duration>1:23:45</itunes:duration><enclosure type=\"audio/mpeg\" url=\"ep.mp3\"/></item>"+
            "<item><enclosure type=\"video/mp4\" url=\"https://media.example.org/show.mp4\"/></item>"+
            "<item><enclosure url=\"ep.mp3\"/></item><item><enclosure url=\"http://example.org/song.mp3\"/></item>"+
            "<item><enclosure url=\"file:///private\"/></item></channel></rss>";
        List<Recording> episodes=Channels.feed(feed,rss);
        check(episodes.size()==2&&episodes.get(0).title.equals("Day & Night")&&episodes.get(0).seconds==5025,"RSS title and duration");
        check(episodes.get(0).url.equals("https://example.org/shows/ep.mp3")&&episodes.get(1).video,"Enclosure links");
        String atom="<feed xmlns=\"http://www.w3.org/2005/Atom\"><entry><title>Walk</title><link rel=\"enclosure\" href=\"/episode.aac\" type=\"audio/aac\"/></entry></feed>";
        check(Channels.feed(feed,atom).size()==1,"Atom entry");
        boolean denied=false;
        try{Channels.feed(feed,"<!DOCTYPE rss><rss/>");}catch(Exception e){denied=true;}check(denied,"No declarations");
        Recording list=Recording.bookmark(4,"Streams","https://example.org/list.m3u");
        List<Recording> rows=Channels.playlist(list,"#EXTM3U\n#EXTINF:-1,Radio\nhttps://stream.example.org/1.mp3\nhttp://example.org/a\n#EXTINF:-1 tvg-id=\"e\",Film\n/live.m3u8\n");
        check(rows.size()==2&&rows.get(1).kind==Recording.TV&&rows.get(0).title.equals("Radio"),"IPTV list");
        check(Channels.playlist(list,"#EXTM3U\n#EXT-X-TARGETDURATION:10\nsegment.ts\n").size()==1,"HLS");
        List<Recording> pls=Channels.playlist(list,"[playlist]\nFile1=https://example.org/music\nTitle1=Hi\nFile2=file:///data/file");
        check(pls.size()==1&&pls.get(0).title.equals("Hi"),"PLS");
        for(String url:new String[]{"file:///music","http://example.org/1","https://[::1]/","https://192.168.1.2/live","https://localhost/",
            "https://a.local/","https://user@example.com/","https://example.org/#","https://example.org/test%0D","https://example.org:0/"})
            check(rules.source(2,"Title",url,0,false).equals("url"),"Non-public address refused");
        say("PASS  RSS and Atom enclosures, playlist and HLS detection, unsafe input checks.");
    }
    void library()throws Exception{
        ui(()->h.tab(0));snap("Oidar");
        tap("All 23");snap("Radio");
        tap("Add web radio");snap("AddRadio");tap("Back");
        tap("Ambient");snap("Station");tap("Back");
        tap("Library");snap("OidarLibrary");tap("Manage library");snap("ConnectRV48");tap("Back");
        tap("Listen");tap("Releases");snap("Releases");tap("Back");
        tap("Add media");snap("AddMedia");tap("Back");
        ui(()->h.search("funk"));snap("FindMusic");tap("Back");
        tap("Podcasts");snap("PodcastIntro");tap("Add podcast");snap("AddPodcast");tap("Back");
        tap("TV");snap("TVIntro");tap("Add TV link");snap("AddTV");
        ui(()->{h.address.setText("http://example.org/channel");h.label.setText("Example");});
        tap("Save to library");check(is(()->!h.problem.getText().toString().isEmpty()),"Cleartext blocked");
        tap("Back");
        List<Recording> added=new ArrayList<>();
        try{
            for(int i=1;i<=4;i++){
                int k=i;String url="https://example.org/oidar-checks-"+k;
                check(shelf.same(url)==null,"No duplicate fixture");
                ui(()->{h.edit(k,null,h::onBackPressed);h.label.setText("Demo "+k);h.address.setText(url);});
                tap("Save to library");Recording item=shelf.same(url);check(item!=null&&item.kind==k,"Saved "+k);added.add(item);
                check(is(()->h.current()==null),"Saving never starts playback");
                check(Recording.restored(item.json()).key.equals(item.key),"Persistence "+k);
                ui(()->h.edit(k,item,h::onBackPressed));ui(()->h.label.setText("Updated "+k));tap("Save changes");
                Recording replacement=shelf.same(url);check(replacement.key.equals(item.key)&&replacement.title.startsWith("Updated"),"Edit");
                added.set(added.size()-1,replacement);
                if(k==Recording.TV||k==Recording.STATION){
                    check(is(()->find(h.root,"Updated "+k)!=null),"Updated personal link listed");
                    check(is(()->h.current()==null),"Editing never starts playback");
                }
            }
            check(!shelf.add(Recording.bookmark(1,"Duplicate",added.get(0).url),null),"No duplicates");
        }finally{
            for(Recording r:added)shelf.remove(r);
        }
        ui(()->h.tab(0));
        say("PASS  Library views, add/update/forget for radio, feed, TV and playlists. No contact with sample links.");
    }
    void playing()throws Exception{
        waitFor(()->h.current()!=null&&h.current().phase==2&&h.current().position>120&&"now".equals(h.page),32,"Playback");
    }
    void stop(){
        ui(()->{if(h.current()!=null)h.current().command(3);h.tab(0);});waitForIdleSync();SystemClock.sleep(480);
    }
    void audio()throws Exception{
        ui(()->h.tab(0));tap("Play mix");playing();
        PlayerService p=h.current();
        check(p.station==12&&p.queue.size()>=2,"Station queue");
        check(is(()->p.session.isActive()&&p.length>1000&&p.focused),"Audio focus and MediaSession");
        snap("NowPlaying");
        tap("Pause");waitFor(()->p.phase==3,6,"Pause");
        int start=p.position;SystemClock.sleep(740);check(is(()->p.position==start),"Paused timeline");
        tap("Play");waitFor(()->p.phase==2&&p.position>start,7,"Resume");
        ui(()->p.rate(1.25f));waitFor(()->p.speed==1.25f,8,"Playback speed");
        ui(()->p.seek(12000));waitFor(()->p.position>=10500,7,"Seek");SystemClock.sleep(700);
        check(p.position>=10500&&p.position<17000,"Playing near seek point");
        ui(()->p.sleep(20));check(p.remaining()>=1190&&p.remaining()<=1200,"Sleep timer");
        tap("Add favourite");check(shelf.starred.contains(p.item.key),"Favourite flag");tap("Remove favourite");
        tap("Play queue");snap("OidarQueue");tap("Back");
        int first=p.index;
        tap("Next track");waitFor(()->p.phase==2&&p.index!=first,10,"Next song");
        tap("Previous track");waitFor(()->p.phase==2&&p.index==first,10,"Previous song");
        ui(()->{p.go(1);p.go(0);p.go(1);});
        waitFor(()->p.index==1&&p.phase==2&&p.position>0,15,"Only latest load starts");
        ui(()->p.timer=SystemClock.elapsedRealtime()+500);
        waitFor(()->p.phase==3&&p.timer==-1,7,"Sleep trigger");ui(()->{p.sleep(-1);p.command(1);});
        waitFor(()->p.phase==2,6,"Play after sleep");
        ui(()->{p.completed=4;p.ended();});
        waitFor(()->p.phase==2&&p.breakNow,10,"Station announcement");
        ui(()->p.advance(1));waitFor(()->p.phase==2&&!p.breakNow,10,"Skip announcement");
        tap("Back");snap("MiniPlayer");
        stop();check(PlayerService.current==null,"Stop releases session");
        say("PASS  Real MP3 decode, focus, active session, pause, transport, speed, seek, timer, favourites, supersession, simulated fifth completion with real station audio, skip and stop.");
    }
    Recording videoFixture()throws Exception{
        check(emulator&&Build.VERSION.SDK_INT>=29,"Test video is emulator-only");
        ContentResolver files=h.getContentResolver();
        ContentValues info=new ContentValues();
        info.put(MediaStore.MediaColumns.DISPLAY_NAME,"Oidar test "+UUID.randomUUID()+".mp4");
        info.put(MediaStore.MediaColumns.MIME_TYPE,"video/mp4");info.put(MediaStore.MediaColumns.IS_PENDING,1);
        generated=files.insert(MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY),info);
        check(generated!=null&&ContentResolver.SCHEME_CONTENT.equals(generated.getScheme()),"Generated test movie");
        try(InputStream input=getContext().getAssets().open("fixtures/Display.mp4");OutputStream output=files.openOutputStream(generated)){
            byte[] buf=new byte[32768];int length;while((length=input.read(buf))>=0)output.write(buf,0,length);
        }
        info.clear();info.put(MediaStore.MediaColumns.IS_PENDING,0);files.update(generated,info,null,null);
        return Recording.local("Video test · 480p",generated.toString(),true);
    }
    void movie()throws Exception{
        Recording clip=videoFixture();
        ui(()->h.play(Collections.singletonList(clip),clip,-1));playing();
        PlayerService p=h.current();
        waitFor(()->p.width>0&&p.height>0&&h.deck.texture!=null,15,"Video size and surface");
        check(p.width==854&&p.height==480&&p.length>=31000,"Decoded dimensions and duration");
        snap("Video");check(is(()->h.deck.stream.getBitmap(18,10)!=null),"Video frame");
        tap("Full screen");waitFor(()->h.page.equals("fullscreen")&&h.deck.texture!=null,6,"Full screen");
        SystemClock.sleep(800);snap("Cinema");
        check(Math.abs((float)h.deck.stream.getWidth()/h.deck.stream.getHeight()-854f/480f)<.015,"Aspect");
        ui(()->h.deck.open(false));ui(()->p.seek(10500));SystemClock.sleep(1150);
        ui(()->p.command(2));int position=p.position;
        check(position>=9000&&position<=14500,"Video seek");
        check(shelf.prefs.getInt("resume."+clip.key,0)==position,"Saved resume point");
        stop();ui(()->h.play(Collections.singletonList(clip),clip,-1));playing();
        waitFor(()->h.current().position>=position-1200,12,"Resume point restored");
        stop();shelf.prefs.edit().remove("resume."+clip.key).apply();
        say("PASS  Locally generated fixture decoded into a real video surface, full-screen aspect, seek, pause, saved resume point and replay.");
    }
    void online()throws Exception{
        String[] podcasts={"https://feeds.npr.org/510318/podcast.xml","https://podcasts.files.bbci.co.uk/p02nq0gn.rss"};
        int success=0;
        for(int i=0;i<podcasts.length;i++){
            int n=i;
            try{
                Recording source=Recording.bookmark(2,n==0?"Up First":"Global News Podcast",podcasts[n]);
                List<Recording> episodes=Channels.load(source);
                check(episodes.size()<=500,"Feed limit");if(episodes.isEmpty())continue;
                for(Recording ep:episodes)check(ep.kind==Recording.EPISODE&&OidarRules.valid(ep.url),"Episode URL");
                say("Podcast feed "+n+" · "+episodes.size()+" HTTPS enclosures.");
                ui(()->h.feedRows(source,episodes,()->h.tab(3)));snap(n==0?"UpFirst":"GlobalNews");success++;
            }catch(IOException unavailable){say("Unavailable podcast feed "+n+" · "+unavailable.getClass().getSimpleName());}
        }
        check(success>0,"Live feed");
        say("PASS  Read public RSS metadata and listed playable enclosures without starting an episode.");
    }
    void network(boolean video)throws Exception{
        String[] urls=video?new String[]{"https://devstreaming-cdn.apple.com/videos/streaming/examples/bipbop_4x3/bipbop_4x3_variant.m3u8",
            "https://devstreaming-cdn.apple.com/videos/streaming/examples/img_bipbop_adv_example_ts/master.m3u8"}:
            new String[]{"https://ice5.somafm.com/groovesalad-128-mp3","https://ice2.somafm.com/groovesalad-128-mp3"};
        for(int i=0;i<urls.length;i++){
            Recording row=Recording.bookmark(video?3:1,video?"HLS test stream":"Groove Salad",urls[i]);
            ui(()->h.play(Collections.singletonList(row),row,-1));
            waitFor(()->h.current()!=null&&h.current().item==row&&(h.current().phase==2||h.current().phase==5),34,"Live source response");
            PlayerService p=h.current();
            if(p.phase==2){
                waitFor(()->p.phase==5||p.position>350,20,"Stream timeline");
                if(p.phase==2&&p.position>350){
                    check(p.item.live()&&p.item.video==video,"Live timeline");
                    if(video)waitFor(()->p.width>0&&p.height>0&&h.deck.texture!=null,20,"HLS decoded frame");
                    say("PASS  HTTPS "+(video?"HLS playback "+p.width+" × "+p.height:"radio playback")+" via "+OidarRules.domain(urls[i])+" at "+p.position+" ms.");
                    stop();return;
                }
            }
            say("Unavailable "+OidarRules.domain(urls[i])+" · "+p.status());stop();
        }
        throw new AssertionError("Neither source played");
    }
    void tour()throws Exception{
        ui(()->h.tab(0));SystemClock.sleep(1600);tap("All 23");SystemClock.sleep(1800);
        tap("Ambient");SystemClock.sleep(1600);tap("Play station");playing();SystemClock.sleep(2300);
        tap("Play queue");SystemClock.sleep(1500);tap("Back");tap("Next track");playing();SystemClock.sleep(1700);
        tap("Pause");SystemClock.sleep(1250);tap("Back");tap("Library");SystemClock.sleep(1550);
        tap("Add media");SystemClock.sleep(1650);tap("Web radio");SystemClock.sleep(1200);tap("Back");
        tap("Podcast feed");SystemClock.sleep(1100);tap("Back");tap("TV channel");SystemClock.sleep(1300);
        stop();SystemClock.sleep(500);
        Recording video=videoFixture();ui(()->h.play(Collections.singletonList(video),video,-1));playing();SystemClock.sleep(2000);
        tap("Full screen");SystemClock.sleep(5200);ui(()->h.deck.open(false));SystemClock.sleep(1350);stop();
    }
    @Override public void onCreate(Bundle b){super.onCreate(b);suite=b.getString("suite","catalog");start();}
    @Override public void onStart(){
        boolean pass=false;Bundle results=new Bundle();
        try{
            emulator=Build.HARDWARE.startsWith("ranchu")||Build.HARDWARE.startsWith("goldfish");
            say("Oidar 0.1.2 · Android "+Build.VERSION.RELEASE+" / "+Build.VERSION.SDK_INT+" · "+Build.SUPPORTED_ABIS[0]);
            shelf=RecordShelf.read(getTargetContext());rules=shelf.rules;
            if(suite.equals("catalog")){catalog();feeds();}
            else if(suite.equals("collection")){
                catalog();
                int[] totals=new int[3];
                for(Recording r:shelf.songs){
                    check(shelf.playable(r)&&prepare(r)>0,"Audio unavailable at "+r.index);
                    totals[shelf.volumes[r.index]]++;
                    if(count%100==0)say("Audio checked "+Arrays.toString(totals));
                }
                say("Audio prepared without starting playback "+Arrays.toString(totals));
            }
            else{
                check(emulator,"Only the read-only catalogue may run outside the isolated emulator");
                Intent intent=new Intent(Intent.ACTION_MAIN).setClassName("art.nu.oidar","art.nu.home.Oidar").addCategory(Intent.CATEGORY_LAUNCHER)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TASK);
                h=(Oidar)startActivitySync(intent);waitForIdleSync();
                waitFor(()->h.visible&&h.shelf!=null&&h.root.getHeight()>0,25,"Opening Oidar");
                switch(suite){
                    case "guide":
                        int opened=0;
                        for(Recording item:shelf.directory){
                            try{
                                if(item.collection()){
                                    List<Recording> eps=Channels.load(item);
                                    check(eps.size()>0,"Empty feed");
                                    say("Feed "+item.title+"  "+eps.size());opened++;
                                }
                            }catch(Exception ex){say("Unavailable "+item.title+"  "+ex.getClass().getSimpleName());}
                        }
                        check(opened==11,"Readable feeds "+opened);
                        break;
                    case "library":library();break;
                    case "audio":audio();break;
                    case "video":movie();break;
                    case "feeds":online();break;
                    case "radio":network(false);break;
                    case "hls":network(true);break;
                    case "tour":tour();break;
                    default:throw new AssertionError("Unknown QA suite");
                }
            }
            pass=true;
        }catch(Throwable failure){
            StringWriter message=new StringWriter();failure.printStackTrace(new PrintWriter(message));
            say(message.toString().substring(0,Math.min(1900,message.toString().length())));
        }finally{
            if(h!=null&&emulator){
                ui(()->{if(h.current()!=null)h.current().command(3);h.finishAndRemoveTask();});
                if(generated!=null)h.getContentResolver().delete(generated,null,null);
            }
            results.putString("stream",(pass?"PASS":"FAIL")+"  "+suite+"  ·  "+count+" assertions\n");finish(pass?Activity.RESULT_OK:Activity.RESULT_CANCELED,results);
        }
    }
}
