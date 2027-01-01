// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.content.res.*;
import android.graphics.*;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.util.*;
import java.util.concurrent.*;
import static android.view.Gravity.*;
import static art.nu.home.Recording.*;

public final class Oidar extends OidarUi {
    static final int PICK=320,PACK=325;
    static final String[] TAB={"record","library","radio","podcast","tv"};
    static final String[] SUB={"Files you choose","Direct HTTPS audio or HLS link","RSS or Atom feed with episodes","Direct HTTPS video or HLS link","M3U, M3U8 or PLS channel list"};
    static final String[] CONTENT={"RV48 Radio 1.2.3","RV48 SoundCloud2.rv48","RV48 SoundCloud3.rv48"};
    RecordShelf shelf;
    OidarRules rules;
    Runnable up,reload,fromDeck;
    String page="starting",stamp="",term="";
    int index=0,turn,volume=-1;
    Future<?> batch;
    boolean visible,showPlayer,editing;
    Deck deck;
    @Override public void onCreate(Bundle b){
        super.onCreate(b);build();deck=new Deck(this);
        if(b!=null){
            index=Math.max(0,Math.min(4,b.getInt("tab")));
            showPlayer=b.getBoolean("player");
        }else showPlayer=PlayerService.SHOW.equals(getIntent().getAction());
        start();
    }
    void start(){
        canvas();page="starting";nav.setVisibility(View.GONE);
        body.setGravity(CENTER);body.addView(glyph("logo",64,GOLD),lp(72,72));gap(12);
        body.addView(title("Oidar",34));gap(8);body.addView(text("Opening your library…",14,MID,false));
        RecordShelf.FILES.execute(()->{
            try{
                RecordShelf data=RecordShelf.read(getApplicationContext());
                ui.post(()->{
                    if(isDestroyed()||isFinishing())return;
                    shelf=data;rules=shelf.rules;tab(index);
                    if(showPlayer&&current()!=null)now();
                    showPlayer=false;
                });
            }catch(Exception issue){
                ui.post(()->{if(isDestroyed())return;body.removeAllViews();hint("Cannot open this library. Check the installed Oidar build.");gap(16);add(pill("Try again",true,this::start));});
            }
        });
    }
    @Override public void onNewIntent(Intent request){
        super.onNewIntent(request);
        if(PlayerService.SHOW.equals(request.getAction())){if(shelf==null)showPlayer=true;else if(current()!=null)now();}
    }
    @Override public void onSaveInstanceState(Bundle b){
        b.putInt("tab",index);b.putBoolean("player","now".equals(page));super.onSaveInstanceState(b);
    }
    @Override public void onConfigurationChanged(Configuration next){
        super.onConfigurationChanged(next);
        if(shelf==null)return;
        if("fullscreen".equals(page)){deck.open(true);return;}
        if(!"edit".equals(page)&&!"feedWaiting".equals(page)&&!"progress".equals(page)&&reload!=null)reload.run();
    }
    @Override public void onResume(){
        super.onResume();visible=true;ui.removeCallbacks(pulse);ui.post(pulse);
        if(("now".equals(page)||"fullscreen".equals(page))&&deck!=null)deck.attach();
    }
    @Override public void onPause(){
        visible=false;ui.removeCallbacks(pulse);if(deck!=null)deck.detach();super.onPause();
    }
    @Override public void onDestroy(){
        if(batch!=null)batch.cancel(true);
        ui.removeCallbacksAndMessages(null);if(deck!=null)deck.clear();super.onDestroy();
    }
    @Override public void onBackPressed(){
        if(up!=null)up.run();else if(index!=0)tab(0);else moveTaskToBack(true);
    }
    void returnPage(){if(reload!=null)reload.run();else tab(index);}
    Runnable origin(){
        final Runnable next=reload;final int y=scroll==null?0:scroll.getScrollY();
        return ()->{if(next==null){tab(index);return;}next.run();ScrollView v=scroll;v.post(()->v.scrollTo(0,y));};
    }
    void screen(String id,String header,Runnable back,Runnable again){
        if(batch!=null){batch.cancel(true);batch=null;}
        turn++;stamp="";up=back;reload=again;page=id;editing=false;deck.clear();
        canvas();bar.setPadding(dp(Math.max(8,side-8)),dp(4),dp(Math.max(8,side-7)),dp(4));
        if(back!=null){
            bar.addView(icon(id.equals("now")?"down":"back","Back",22,FG,0,this::onBackPressed),lp(46,48));space(bar,2);
        }else{
            space(bar,6);bar.addView(glyph("logo",28,GOLD),lp(30,40));space(bar,8);
        }
        TextView heading=trim(title(header,back!=null?21:27),1);
        heading.setAccessibilityHeading(true);grow(bar,heading);
        if(back==null){
            bar.addView(icon("search","Search library",22,FG,0,()->search("")),lp(46,46));space(bar,3);
            bar.addView(icon("add","Add media",22,INK,GOLD,this::addMenu),lp(43,43));space(bar,6);
        }
        bottom(true);
    }
    void bottom(boolean force){
        if(shelf==null)return;
        boolean hide="now".equals(page)||"fullscreen".equals(page)||"queue".equals(page)||"edit".equals(page)||"progress".equals(page);
        PlayerService p=current();
        String key=(hide?"0":"1")+"."+index+"."+(p==null?"-":p.item.key+"."+p.phase+"."+p.canPlay+"."+p.status());
        if(!force&&key.equals(stamp))return;
        stamp=key;nav.removeAllViews();mini.removeAllViews();
        nav.setVisibility(hide?View.GONE:View.VISIBLE);mini.setVisibility(!hide&&p!=null?View.VISIBLE:View.GONE);
        if(hide)return;
        nav.setBackgroundColor(BASE);pad(nav,Math.max(4,(width()-740)/2),3);
        for(int i=0;i<5;i++){
            int to=i,tint=i==index?GOLD:MID;
            LinearLayout b=col();b.setGravity(CENTER);b.setMinimumHeight(dp(height()<620?54:63));
            b.addView(glyph(TAB[i],23,tint),lp(28,27));space(b,3);
            TextView word=trim(text(rules.titles[i],width()<360?10:11,tint,true),1);word.setGravity(CENTER);full(b,word);
            click(b,rules.titles[i],0,18,0,()->tab(to));b.setSelected(i==index);grow(nav,b);
        }
        if(p==null)return;
        Recording item=p.item;
        LinearLayout wrap=row();pad(wrap,9,7);
        wrap.addView(art(item.art,46,9,iconFor(item)),lp(46,46));space(wrap,11);
        LinearLayout details=col();full(details,trim(text(item.title,15,FG,true),1));space(details,3);
        full(details,trim(text((p.phase==1||p.phase==5?p.status():item.by),12,MID,false),1));grow(wrap,details);
        click(wrap,"Now playing. "+item.title,PANEL,16,LINE,this::now);
        boolean playing=deck.playing(p);
        wrap.addView(icon(playing?"pause":"play",playing?"Pause":"Play",22,INK,GOLD,()->p.command(0)),lp(43,43));
        wrap.addView(icon("next","Next track",20,FG,0,()->p.advance(1)),lp(43,43));
        mini.setPadding(dp(Math.max(9,side-9)),dp(5),dp(Math.max(9,side-9)),dp(5));
        full(mini,wrap);
    }
    PlayerService current(){PlayerService p=PlayerService.current;return p==null||p.item==null||p.dead?null:p;}
    final Runnable pulse=new Runnable(){
        public void run(){
            if(!visible)return;
            if(shelf!=null){
                if("now".equals(page)||"fullscreen".equals(page))deck.tick();
                else bottom(false);
            }
            ui.postDelayed(this,330);
        }
    };
    void now(){
        if(current()==null&&PlayerService.pending==null){note("Choose something to play first.");return;}
        if(!"now".equals(page)&&!"fullscreen".equals(page)&&!"queue".equals(page))fromDeck=origin();
        deck.open(false);
    }
    void leaveDeck(){
        deck.clear();if(fromDeck!=null){Runnable back=fromDeck;fromDeck=null;back.run();}else tab(index);
    }
    void tab(int next){
        if(shelf==null||next<0||next>=5)return;
        fromDeck=null;index=next;
        screen("tab"+next,next==0?"Oidar":rules.titles[next],null,()->tab(next));
        if(next==0)listen();else if(next==1)library();else if(next==2)radio();else broadcasts(next==3?FEED:TV);
    }
    List<Recording> of(int kind){
        List<Recording> items=new ArrayList<>();for(Recording r:shelf.added)if(r.kind==kind)items.add(r);return items;
    }
    String iconFor(Recording item){
        if(item.video)return "tv";
        if(item.kind==FEED||item.kind==EPISODE)return "podcast";
        if(item.kind==LIST)return "queue";if(item.kind==STATION)return "radio";return "music";
    }
    void play(List<Recording> pool,Recording selection,int token){
        if(selection.collection()){feed(selection,origin());return;}
        if(!shelf.playable(selection)){packs();note("Connect "+shelf.missing(selection)+" to play this track.");return;}
        List<Recording> available=shelf.ready(pool);
        int start=available.indexOf(selection);
        if(start<0||available.size()>1000){available=Collections.singletonList(selection);start=0;}
        PlayerService.start(this,available,start,token);
        if(PlayerService.pending==null&&!PlayerService.problem.isEmpty()){note(PlayerService.problem);return;}
        now();
    }
    void startStation(int id){
        RecordShelf.SetList group=shelf.stations.get(id);List<Recording> all=shelf.ready(group.songs);
        if(all.isEmpty()){packs();return;}
        play(all,all.get(0),id);
    }
    void listen(){
        int station=12;
        RecordShelf.SetList hero=shelf.stations.get(station);
        int span=width()-2*side;
        LinearLayout deck=row();pad(deck,15,17);
        int cover=Math.min(181,Math.max(92,(int)(span*.43)));
        LinearLayout words=col();
        full(words,tag("RV48  /  13",GOLD));space(words,11);
        full(words,title(hero.title,34));space(words,3);
        full(words,text("Station mix",13,0xffcecac3,false));space(words,19);
        TextView play=pill("Play mix",true,()->startStation(station));play.setMinimumWidth(dp(104));words.addView(play,lp(AUTO,AUTO));
        grow(deck,words);space(deck,9);
        FrameLayout vinyl=new FrameLayout(this);
        vinyl.setBackground(shape(INK,cover,0));
        for(int i=1;i<=5;i++){
            View ring=new View(this);ring.setBackground(shape(0,cover,0xff303030));
            int w=dp(cover-6*i);vinyl.addView(ring,new FrameLayout.LayoutParams(w,w,CENTER));
        }
        int art=dp(Math.round(cover*.77f));vinyl.addView(art(hero.cover,cover,cover,"record"),new FrameLayout.LayoutParams(art,art,CENTER));
        deck.addView(vinyl,lp(cover,cover));click(deck,"Lo-fi · Open station",0xff21221f,24,0,()->station(station));add(deck);
        if(!shelf.recent.isEmpty()){
            List<Recording> recent=shelf.byKeys(shelf.recent);
            if(!recent.isEmpty()){
                section("Recently played","History",()->showList("History",shelf.byKeys(shelf.recent),-1,origin()));
                tracks(recent,0,Math.min(3,recent.size()),-1);
            }
        }
        section("Stations","All 23",()->tab(2));
        rail(new int[]{18,6,16,9,0,1,7,11,4,8},true);
        section("From the collection","Releases",this::albums);
        ArrayList<Integer> available=new ArrayList<>();
        for(int i=0;i<shelf.albums.size();i++)if(!shelf.ready(shelf.albums.get(i).songs).isEmpty())available.add(i);
        int[] choices=new int[Math.min(12,available.size())];for(int i=0;i<choices.length;i++)choices[i]=available.get(i);
        rail(choices,false);
        section("In rotation","All tracks",()->showList("Available tracks",shelf.ready(shelf.songs),-1,origin()));
        List<Recording> all=shelf.ready(shelf.songs);tracks(all,0,Math.min(6,all.size()),-1);
    }
    void rail(int[] indices,boolean station){
        HorizontalScrollView x=new HorizontalScrollView(this);x.setHorizontalScrollBarEnabled(false);
        LinearLayout box=row();int size=Math.max(95,Math.min(station?122:162,(width()-2*side)/(station?3:2)-10));
        for(int i:indices){
            if(box.getChildCount()>0)space(box,14);
            box.addView(coverCard(i,size,station),lp(size,AUTO));
        }
        box.setGravity(TOP);x.addView(box);add(x);
    }
    LinearLayout coverCard(int i,int size,boolean radio){
        RecordShelf.SetList set=radio?shelf.stations.get(i):shelf.albums.get(i);
        LinearLayout tile=col();tile.setGravity(radio?CENTER_HORIZONTAL:START);
        tile.addView(art(set.cover,size,radio?size:14,"record"),lp(size,size));space(tile,9);
        TextView label=trim(text(set.title,radio?14:15,FG,true),2);label.setGravity(radio?CENTER:START);
        full(tile,label);
        int available=shelf.ready(set.songs).size();
        if(!radio){space(tile,4);full(tile,text(available==0?"Connect library":available+" available",12,DIM,false));}
        click(tile,set.title,0,15,0,()->{if(radio)station(i);else album(i);});
        if(radio)tile.setOnLongClickListener(v->{startStation(i);return true;});
        return tile;
    }
    void grid(boolean radio){
        int columns=rules.value(11,width()-side*2,Math.round(getResources().getConfiguration().fontScale*100));
        if(radio&&width()>=370&&getResources().getConfiguration().fontScale<=1.1)columns=Math.max(3,columns);
        int width=(width()-side*2-(columns-1)*15)/columns;
        int n=(radio?shelf.stations:shelf.albums).size();
        LinearLayout box=null;
        for(int i=0;i<n;i++){
            if(i%columns==0){
                if(i>0)gap(20);box=row();box.setGravity(TOP);add(box);
            }else space(box,15);
            box.addView(coverCard(i,width,radio),lp(width,AUTO));
        }
    }
    void albums(){
        Runnable back=origin();releaseGrid(back);
    }
    void releaseGrid(Runnable back){
        screen("albums","Releases",back,()->releaseGrid(back));
        List<Recording> available=shelf.ready(shelf.songs);
        hint("76 releases  ·  "+available.size()+" playable tracks");gap(17);grid(false);
    }
    void radio(){
        List<Recording> stations=of(STATION);
        option("add","Add web radio","Direct audio or HLS stream",()->edit(STATION,null,origin()));
        if(!stations.isEmpty()){section("My web radios","",null);tracks(stations,0,stations.size(),-1);}
        else if(of(LIST).isEmpty()){
            gap(8);hint("No web radios yet. Add a link above, then tap the station to listen.");
        }
        for(Recording row:of(LIST))track(row,Collections.singletonList(row),-1);
        section("RV48 stations","Connect",this::packs);
        grid(true);
        gap(18);boolean on=shelf.prefs.getBoolean("breaks",true);
        option("radio","Station breaks",on?"On · after five full tracks":"Off",()->{shelf.prefs.edit().putBoolean("breaks",!on).apply();tab(2);});
    }
    void station(int i){group(shelf.stations.get(i),i,origin());}
    void album(int i){group(shelf.albums.get(i),-1,origin());}
    void group(RecordShelf.SetList set,int station,Runnable back){
        screen(station<0?"album":"station",station<0?"Release":"Station",back,()->group(set,station,back));
        List<Recording> playable=shelf.ready(set.songs);
        int size=Math.min(240,(width()-side*2)*2/3);
        LinearLayout top=col();top.setGravity(CENTER);
        top.addView(art(set.cover,size,station<0?20:size,"record"),lp(size,size));space(top,18);
        TextView name=title(set.title,27);name.setGravity(CENTER);full(top,name);space(top,8);
        top.addView(text(playable.size()+" of "+set.songs.size()+" tracks available",14,MID,false));space(top,19);add(top);
        if(playable.isEmpty())add(pill("Connect library",true,this::packs));
        else add(pill(station<0?"Play release":"Play station",true,()->play(playable,playable.get(0),station)));
        if(playable.size()<set.songs.size()){
            gap(9);add(pill("Connect more music",false,this::packs));
            section("Available now","",null);
        }else gap(17);
        pageTracks(playable,station);
        if(playable.size()<set.songs.size()){
            List<Recording> missing=new ArrayList<>();for(Recording r:set.songs)if(!shelf.playable(r))missing.add(r);
            section("More in this collection","",null);pageTracks(missing,station);
        }
    }
    void library(){
        int ready=shelf.ready(shelf.songs).size();
        LinearLayout banner=col();pad(banner,17,18);banner.setBackground(shape(PANEL,19,0));
        full(banner,tag("RV48  /  Library",GOLD));space(banner,13);
        full(banner,title(ready+" of 787 tracks",24));space(banner,14);
        ProgressBar meter=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        meter.setProgressTintList(ColorStateList.valueOf(GOLD));meter.setMax(787);meter.setProgress(ready);
        banner.addView(meter,lp(ALL,9));space(banner,10);
        full(banner,text("76 releases   ·   23 stations",14,MID,false));space(banner,16);
        full(banner,pill("Manage library",false,this::packs));add(banner);
        section("Your library","Add",this::addMenu);
        option("favourite","Favourites",shelf.starred.size()+" saved",()->showList("Favourites",shelf.byKeys(shelf.starred),-1,origin()));
        option("time","History",shelf.recent.size()+" recent items",()->showList("History",shelf.byKeys(shelf.recent),-1,origin()));
        option("file","Local files",of(LOCAL).size()+" audio and video files",()->showList("Local files",of(LOCAL),-1,origin()));
        option("queue","Links and feeds",links().size()+" added",()->showList("Links and feeds",links(),-1,origin()));
        section("RV48","",null);
        option("record","Releases","Browse covers",this::albums);
        option("music","Available tracks",ready+" ready to play",()->showList("Available tracks",shelf.ready(shelf.songs),-1,origin()));
        option("library","Full catalogue","Browse 787 titles",()->showList("Full catalogue",shelf.songs,-1,origin()));
        gap(18);hint("Oidar 0.1.2   /   Made with nu_");
    }
    List<Recording> links(){
        List<Recording> entries=new ArrayList<>();for(Recording r:shelf.added)if(!r.local())entries.add(r);return entries;
    }
    void tracks(List<Recording> list,int from,int end,int channel){
        for(int i=from;i<end;i++)track(list.get(i),list,channel);
    }
    void pageTracks(List<Recording> songs,int station){trackPage(songs,0,station);}
    void trackPage(List<Recording> songs,int start,int station){
        int end=Math.min(start+48,songs.size());
        tracks(songs,start,end,station);
        if(end<songs.size()){
            LinearLayout wrap=col();add(wrap);
            TextView next=pill("Show more  ·  "+(songs.size()-end)+" left",false,()->{
                wrap.removeAllViews();LinearLayout original=body;
                try{body=wrap;trackPage(songs,end,station);}finally{body=original;}
            });
            full(wrap,next);
        }
    }
    void track(Recording item,List<Recording> all,int station){
        boolean usable=shelf.playable(item);
        LinearLayout outer=row();pad(outer,0,7);outer.setMinimumHeight(dp(66));
        outer.addView(art(item.art,49,10,iconFor(item)),lp(49,49));space(outer,12);
        LinearLayout meta=col();
        boolean current=current()!=null&&current().item.key.equals(item.key);
        full(meta,trim(text(item.title,15,current?GOLD:usable?FG:MID,true),item.kind==EPISODE?3:2));space(meta,4);
        String by=usable?item.by:"Needs "+shelf.missing(item);
        if(item.seconds>0&&usable)by=OidarRules.clock(item.seconds)+"  ·  "+by;
        if(!item.file()&&!item.collection()&&item.kind!=EPISODE&&!by.equals(OidarRules.domain(item.url)))by+="  ·  "+OidarRules.domain(item.url);
        full(meta,trim(text(by,13,MID,false),1));grow(outer,meta);
        if(shelf.starred.contains(item.key))outer.addView(glyph("saved",14,GOLD),lp(17,26));
        if(item.kind==EPISODE)outer.addView(glyph("play",17,GOLD),lp(42,44));
        else outer.addView(icon("dots","Options for "+item.title,18,MID,0,()->actions(item)),lp(41,44));
        click(outer,item.title+". "+by,0,12,0,()->play(all,item,station));
        outer.setOnLongClickListener(v->{actions(item);return true;});
        add(outer);
    }
    void actions(Recording item){
        if(shelf.directory.contains(item)){
            edit(item.kind,null,origin(),item.title,item.url);return;
        }
        if(!shelf.added.contains(item)&&item.kind!=SONG){
            if(item.kind!=EPISODE&&item.live())edit(item.kind,null,origin(),item.title,item.url);
            else note("Open the series to find this episode.");return;
        }
        boolean saved=shelf.starred.contains(item.key);
        List<String> options=new ArrayList<>();
        options.add(saved?"Remove from favourites":"Add to favourites");
        if(shelf.playable(item)&&!item.collection())options.add("Play now");
        if(item.kind==SONG)options.add("View release");
        if(item.kind!=SONG&&!item.local())options.add("Edit link");
        if(item.kind!=SONG)options.add("Remove from library");
        new AlertDialog.Builder(this).setTitle(item.title)
            .setItems(options.toArray(new String[0]),(d,n)->{
                String option=options.get(n);
                if(n==0){shelf.star(item);origin().run();}
                else if(option.equals("View release")){
                    for(RecordShelf.SetList group:shelf.albums)if(group.songs.contains(item)){group(group,-1,origin());return;}
                }else if(option.equals("Edit link"))edit(item.kind,item,origin());
                else if(option.equals("Remove from library"))forget(item);
                else play(Collections.singletonList(item),item,-1);
            }).show();
    }
    void forget(Recording item){
        ask("Remove “"+item.title+"”?","This removes the entry from Oidar. Files on your device stay where they are.","Remove",()->{
            try{
                if(current()!=null&&current().queue.contains(item))current().command(3);
                shelf.remove(item);tab(index);
            }catch(Exception e){note("Unable to update the library.");}
        });
    }
    void showList(String name,List<Recording> list,int station,Runnable back){
        screen("tracks",name,back,()->{
            List<Recording> copy=list;
            if(name.equals("Favourites"))copy=shelf.byKeys(shelf.starred);
            if(name.equals("History"))copy=shelf.byKeys(shelf.recent);
            showList(name,copy,station,back);
        });
        if(list.isEmpty()){
            if(name.equals("Local files")){option("file","Choose media","Pick audio and video in Android",()->pick(-1));return;}
            if(name.equals("Links and feeds")){option("add","Add a source","Radio, podcasts, TV and playlists",this::addMenu);return;}
            hint(name.equals("Favourites")?"Tap the heart while listening, or use the menu next to a track.":"Play something to see it here.");return;
        }
        List<Recording> ready=shelf.ready(list);
        headerCount(list);
        if(name.equals("History")){
            bar.addView(icon("close","Clear history",20,MID,0,()->ask("Clear history?","Your favourites and files stay in place.","Clear",()->{
                shelf.recent.clear();shelf.prefs.edit().remove("recent").apply();back.run();
            })),lp(46,46));
        }
        if(!ready.isEmpty()&&ready.size()<=1000&&ready.stream().allMatch(Recording::file)){
            add(pill("Play available  ·  "+ready.size(),true,()->play(ready,ready.get(0),station)));gap(14);
        }
        pageTracks(list,station);
    }
    void headerCount(List<Recording> rows){add(tag(rows.size()+(rows.size()==1?" item":" items"),MID));gap(12);}
    void search(String value){
        Runnable back=origin();find(value,back);
    }
    void find(String value,Runnable back){
        screen("search","Search",back,()->find(term,back));term=value;
        EditText filter=input(value,"Track, release, station or source",120);add(filter);gap(10);
        TextView status=text("Browse the full RV48 collection and your saved media.",14,MID,false);add(status);
        LinearLayout results=col();add(results);
        Runnable run=()->{
            term=filter.getText().toString().trim();String q=term.toLowerCase(Locale.ROOT);
            results.removeAllViews();
            if(q.isEmpty()){status.setText("Browse the full RV48 collection and your saved media.");return;}
            LinearLayout parent=body;body=results;
            try{
                int matched=0;
                for(int i=0;i<shelf.stations.size();i++){
                    int id=i;RecordShelf.SetList radio=shelf.stations.get(i);
                    if(radio.title.toLowerCase(Locale.ROOT).contains(q)){matched++;option("radio",radio.title,"Station",()->station(id));}
                }
                List<Recording> list=new ArrayList<>(shelf.added);list.addAll(shelf.songs);
                List<Recording> visible=new ArrayList<>(),more=new ArrayList<>();
                for(Recording r:list)if((r.title+" "+r.by).toLowerCase(Locale.ROOT).contains(q)){
                    if(shelf.playable(r))visible.add(r);else more.add(r);
                }
                visible.addAll(more);matched+=visible.size();
                tracks(visible,0,Math.min(45,visible.size()),-1);
                status.setText(matched==0?"No matches. Try a shorter name.":matched+" results"+(visible.size()>45?" · First 45 tracks":""));
            }finally{body=parent;}
        };
        filter.addTextChangedListener(new android.text.TextWatcher(){
            public void beforeTextChanged(CharSequence s,int a,int b,int c){}
            public void onTextChanged(CharSequence s,int a,int b,int c){}
            public void afterTextChanged(android.text.Editable s){
                int request=++turn;
                ui.postDelayed(()->{if(request==turn&&"search".equals(page))run.run();},190);
            }
        });
        filter.setOnEditorActionListener((v,a,e)->{hide();run.run();return true;});
        run.run();if(value.isEmpty()){
            filter.requestFocus();filter.post(()->{if(filter.isAttachedToWindow())getSystemService(InputMethodManager.class).showSoftInput(filter,InputMethodManager.SHOW_IMPLICIT);});
        }
    }
    void broadcasts(int kind){
        boolean podcast=kind==FEED;
        List<Recording> rows=of(kind);
        if(!podcast)rows.addAll(of(LIST));
        option("add",podcast?"Add podcast":"Add TV link",SUB[kind],()->edit(kind,null,origin()));
        if(!rows.isEmpty()){
            section(podcast?"Following":"My channels","",null);pageTracks(rows,-1);
        }
        if(podcast){
            List<Recording> featured=new ArrayList<>();
            for(Recording row:shelf.directory)
                if(row.kind==FEED&&shelf.same(row.url)==null)featured.add(row);
            if(!featured.isEmpty()){
                section("Popular podcasts","",null);
                hint("Choose a show for the latest episodes.");gap(8);
                for(Recording row:featured)track(row,Collections.singletonList(row),-1);
            }
            gap(18);hint("Open a feed to refresh its episodes. Playback starts only when you choose one.");
        }else{
            gap(14);option("queue","Add a playlist",SUB[LIST],()->edit(LIST,null,origin()));
            if(rows.isEmpty()){
                gap(30);
                LinearLayout empty=col();empty.setGravity(CENTER);
                empty.addView(glyph("tv",42,MID),lp(60,58));space(empty,10);
                full(empty,title("No TV channels yet",21));
                add(empty);
            }
            gap(18);hint("Use a direct HTTPS video or HLS link. Your channels stay on this device. Tap a channel to connect.");
        }
    }
    void addMenu(){
        Runnable back=origin();options(back);
    }
    void options(Runnable back){
        screen("add","Add media",back,()->options(back));
        hint("Play your own files or add a source to your library.");gap(15);
        String[] icons={"file","radio","podcast","tv","queue"};
        for(int i=0;i<5;i++){
            int kind=i;
            option(icons[i],rules.titles[5+i],SUB[i],()->{if(kind==0)pick(-1);else edit(kind,null,origin());});
        }
        section("More music","",null);option("record","Connect RV48 library","Use the original player or your music packs",this::packs);
    }
    void edit(int kind,Recording item,Runnable back){edit(kind,item,back,item==null?"":item.title,item==null?"":item.url);}
    EditText label,address;
    TextView problem;
    void edit(int kind,Recording item,Runnable back,String name,String link){
        screen("edit",(item==null?"Add ":"Edit ")+rules.titles[5+kind].toLowerCase(Locale.ROOT),back,()->edit(kind,item,back,name,link));
        editing=true;add(title(rules.titles[5+kind],26));gap(8);hint(SUB[kind]);gap(23);
        label=input(name,"Name (optional)",80);add(label);gap(12);
        address=input(link,"https://",2048);address.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_URI|android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        address.setTypeface(regular);
        add(address);gap(16);
        add(pill(item==null?"Save to library":"Save changes",true,()->{
            String title=label.getText().toString().trim(),url=address.getText().toString().trim();
            String result=rules.source(kind,title,url,shelf.added.size(),item!=null);
            if("name".equals(result)){problem.setText("Use up to 80 plain characters for the name.");return;}
            if("url".equals(result)){problem.setText("Use a public HTTPS address without a sign-in, IP address or fragment.");return;}
            if("limit".equals(result)){problem.setText("Remove a source first. The library holds 200 additions.");return;}
            if(!Arrays.asList("feed","stream","playlist").contains(result)){problem.setText("Unsupported source.");return;}
            try{
                Recording row=item==null?Recording.bookmark(kind,title,url):item.change(kind,title,url);
                if(!shelf.add(row,item)){problem.setText("That link is already in your library.");return;}
                if(item!=null&&current()!=null&&current().queue.contains(item))current().command(3);
                tab(kind==STATION?2:kind==FEED?3:4);note(item==null?"Source saved":"Source updated");
            }catch(Exception e){problem.setText("Could not save this link.");}
        }));
        gap(10);problem=text("",14,GOLD,true);problem.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);add(problem);gap(8);
        hint("Saved on this device. Opening a feed or stream contacts its provider. Avoid links containing personal access tokens.");
        address.setOnEditorActionListener((v,a,e)->{hide();return true;});
    }
    void feed(Recording source,Runnable back){
        screen("feedWaiting",source.title,back,()->feed(source,back));
        int token=turn;ProgressBar wheel=new ProgressBar(this);wheel.setIndeterminateTintList(ColorStateList.valueOf(GOLD));
        body.addView(wheel,lp(36,36));gap(16);hint("Reading "+OidarRules.domain(source.url)+"…");gap(12);add(pill("Cancel",false,back));
        batch=RecordShelf.CHANNELS.submit(()->{
            try{
                List<Recording> items=Channels.load(source);
                ui.post(()->{if(token==turn&&!isDestroyed())feedRows(source,items,back);});
            }catch(Exception e){ui.post(()->{
                if(token!=turn||isDestroyed())return;
                screen("feedError",source.title,back,()->feed(source,back));
                hint("The source didn’t return a readable feed or playlist. Check the link and connection.");gap(18);
                pair(shelf.directory.contains(source)?"Back":"Edit source",shelf.directory.contains(source)?back:()->edit(source.kind,source,back),"Try again",()->feed(source,back));
            });}
        });
    }
    void feedRows(Recording source,List<Recording> rows,Runnable back){
        screen("feed",source.title,back,()->feedRows(source,rows,back));
        boolean series=source.kind==FEED;
        bar.addView(icon("dots","Manage source",20,FG,PANEL,()->actions(source)),lp(44,44));
        add(tag(OidarRules.domain(source.url),GOLD));gap(10);add(title(source.title,26));
        section(rows.size()+(series?" episodes":" channels"),"Refresh",()->feed(source,back));
        if(rows.isEmpty())hint("No playable HTTPS enclosures were found. Check that the link points to a public audio or video source.");
        else{
            hint("Select an item to play it. Media can come from sites other than this source.");gap(13);
            pageTracks(rows,-1);
        }
    }
    void packs(){volumeScreen(origin());}
    void volumeScreen(Runnable back){
        screen("packs","Manage library",back,()->volumeScreen(back));
        int available=shelf.ready(shelf.songs).size();
        add(title(available+" tracks ready",27));gap(8);
        hint("Oidar includes 24 tracks, 23 stations and 138 short station announcements. Connect your RV48 collection for more.");gap(15);
        for(int i=0;i<CONTENT.length;i++){
            int v=i;boolean mounted=shelf.mounted[i],shared=i==0&&shelf.companion!=null;
            String detail=!mounted&&shelf.offline[v]!=null?(shelf.cached(v)?"Stored in Oidar · Tap to disconnect":"Stored in Oidar · Tap to reconnect"):mounted?"Connected · Tap to disconnect":shared?"Available from the installed RV48 player":i==0?"Select the original 1.2.3 APK as a music library":"Choose this music pack in Files";
            option(mounted||shared?"check":"file",CONTENT[i],detail,()->{
                if(shelf.mounted[v]){
                    ask("Disconnect this file?","Oidar will forget the link. The original file stays in place.","Disconnect",()->{
                        if(current()!=null)current().command(3);
                        shelf.detach(v);volumeScreen(back);
                    });
                }else if(shelf.offline[v]!=null){
                    if(shelf.cached(v)&&current()!=null)current().command(3);
                    shelf.prefs.edit().putBoolean("hidden"+v,shelf.cached(v)).apply();
                    volumeScreen(back);
                }else if(v==0&&shelf.companion!=null)note("The matching RV48 installation is already connected.");
                else pick(v);
            });
        }
        gap(18);add(pill("Check for music",false,()->{
            screen("progress","Checking library",back,null);hint("Verifying access to your music files…");int token=turn;
            RecordShelf.FILES.execute(()->{shelf.refresh();ui.post(()->{if(!isDestroyed()&&turn==token)volumeScreen(back);});});
        }));gap(18);
        hint("Full collection · 787 tracks. Select original local files with the Android picker. Oidar verifies the file against the release and reads music only. It never installs a package.");
    }
    void pick(int v){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
            .setType("*/*");
        if(v<0)i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true).putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"audio/*","video/*"});
        else i.putExtra(Intent.EXTRA_LOCAL_ONLY,true);
        try{startActivityForResult(i,v<0?PICK:PACK+v);}catch(RuntimeException unavailable){note("No file picker is available.");}
    }
    @Override public void onActivityResult(int request,int result,Intent response){
        super.onActivityResult(request,result,response);
        if(result!=RESULT_OK||response==null)return;
        if(request!=PICK&&(request<PACK||request>=PACK+3))return;
        ArrayList<Uri> uris=new ArrayList<>();
        if(response.getData()!=null)uris.add(response.getData());
        ClipData clip=response.getClipData();
        if(clip!=null)for(int i=0;i<clip.getItemCount()&&uris.size()<32;i++){
            Uri src=clip.getItemAt(i).getUri();
            if(src!=null&&!uris.contains(src))uris.add(src);
        }
        if(uris.isEmpty())return;
        int v=request==PICK?-1:request-PACK;
        RecordShelf.FILES.execute(()->{
            try{
                RecordShelf data=RecordShelf.read(getApplicationContext());
                ui.post(()->{if(!isDestroyed()){shelf=data;rules=data.rules;importFiles(uris,v);}});
            }catch(Exception e){ui.post(()->note("Library unavailable."));}
        });
    }
    void importFiles(List<Uri> uris,int v){
        Runnable back=()->tab(1);
        screen("progress",v>=0?"Connect library":"Import media",back,null);
        int request=turn;
        ProgressBar spinner=new ProgressBar(this);spinner.setIndeterminateTintList(ColorStateList.valueOf(GOLD));
        body.addView(spinner,lp(38,38));gap(18);
        hint(v<0?"Adding the files you chose…":"Checking the size and fingerprint of the original file. Large music packs can take a moment.");
        RecordShelf data=shelf;
        RecordShelf.FILES.execute(()->{
            if(v>=0){
                try{data.mount(v,uris.get(0));ui.post(()->{
                    if(turn==request&&!isDestroyed()){volumeScreen(back);note("Library connected");}
                });}catch(Exception e){ui.post(()->{
                    if(turn==request&&!isDestroyed()){volumeScreen(back);note("Choose the original local "+CONTENT[v]+" file.");}
                });}
                return;
            }
            List<Recording> picked=new ArrayList<>();
            for(Uri uri:uris)try{picked.add(data.picked(uri));}catch(Exception ignored){}
            ui.post(()->{
                int kept=0;
                for(Recording row:picked){
                    try{if(data.add(row,null)){kept++;continue;}}catch(Exception ignored){}
                    data.release(row.url);
                }
                if(!isDestroyed()&&turn==request){
                    showList("Local files",of(LOCAL),-1,back);
                    note(kept+" of "+uris.size()+" added · Up to 32 at once, no duplicates.");
                }
            });
        });
    }
}
