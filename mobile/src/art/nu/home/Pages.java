// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.text.TextUtils;
import android.view.*;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.*;
import java.util.*;
import static android.view.Gravity.*;

/** Touch, accessibility and installed-app bridge for the nu_ pages policy. */
final class Pages {
    static final String KEY="pages.1";
    final Home h;
    Shelves layout;
    final LinkedHashMap<String,Item> icons=new LinkedHashMap<>();
    Frame frame;
    LinearLayout welcome;
    FrameLayout homeArea;
    Positions dots;
    int index,request;
    String focus="",wanted="";
    boolean refreshing,failed;
    Pages(Home owner){h=owner;}
    static final class Item {
        final String id,label,glyph;
        final Library.Entry entry;
        final Runnable action;
        Item(String k,String l,String g,Library.Entry e,Runnable a){id=k;label=l;glyph=g;entry=e;action=a;}
    }
    void detach(){
        request++;refreshing=false;frame=null;welcome=null;homeArea=null;dots=null;
    }
    void attach(LinearLayout clock){
        welcome=clock;
        frame=new Frame();frame.setMinimumHeight(h.dp(h.height()<740?264:312));
        LinearLayout.LayoutParams area=h.lp(Home.ALL,Home.AUTO);area.weight=1;
        h.body.addView(frame,area);
        LinearLayout nav=h.row();h.pad(nav,4,0);
        View left=h.glyph("Next",17,h.accent);left.setScaleX(-1);
        View right=h.glyph("Next",17,h.accent);
        h.button(left,"Previous page",0,20,0,()->go(index-1,true));
        h.button(right,"Next page",0,20,0,()->go(index+1,true));
        nav.addView(left,h.lp(50,42));
        dots=new Positions(left,right);
        h.button(dots,"App pages",0,26,0,this::overview);
        nav.addView(dots,h.wt(42,1));
        nav.addView(right,h.lp(50,42));h.add(nav);
        if(h.height()>=800)h.gap(5);
        frame.render();refresh();
    }
    void refresh(){
        if(refreshing||frame==null)return;
        final int ticket=++request;
        final String state=h.prefs.getString(KEY,"");
        refreshing=true;
        h.packages.execute(()->{
            try{
                List<Library.Entry> apps=h.library.launchers();
                Shelves s=new Shelves(h.auku.packageProgram("Pages"),state);
                LinkedHashMap<String,Item> list=new LinkedHashMap<>();
                List<Object> actions=h.auku.decision(5);
                for(int i=0;i<actions.size();i+=3){
                    String action=(String)actions.get(i),glyph=(String)actions.get(i+1),name=(String)actions.get(i+2);
                    list.put(name,new Item(name,name,glyph,null,()->h.auku.buttonAction(action)));
                }
                for(Routines.Saved routine:h.auku.routines.saved()){
                    String rid="routine."+routine.id;
                    list.put(rid,new Item(rid,routine.title,"Switch",null,()->h.auku.routines.open(routine.id)));
                }
                for(String id:list.keySet())s.origin.put(id,"nu");
                for(Library.Entry e:apps){
                    String id=e.component.flattenToString();
                    String category=s.classify(e.id,h.library.isGame(e),e.info.activityInfo.applicationInfo.category);
                    s.origin.put(id,category);
                    list.put(id,new Item(id,e.title,null,e,()->h.library.launch(e)));
                }
                h.main.post(()->{
                    if(ticket!=request||h.isDestroyed())return;
                    refreshing=false;failed=false;
                    Set<String> now=s.origin.keySet();
                    if(layout!=null)for(String old:icons.keySet())if(!now.contains(old))h.library.icons.remove(old);
                    icons.clear();icons.putAll(list);layout=s;
                    resize();
                });
            }catch(Exception ex){
                h.main.post(()->{
                    if(ticket!=request||h.isDestroyed())return;
                    failed=true;refreshing=false;
                    if(dots!=null)dots.update();
                });
            }
        });
    }
    int total(){return layout==null?1:1+layout.pages.size();}
    void resize(){
        if(frame==null||layout==null||frame.getWidth()<=0||frame.getHeight()<=0)return;
        float d=h.getResources().getDisplayMetrics().density;
        int w=Math.round(frame.getWidth()/d),height=Math.round(frame.getHeight()/d);
        int fs=Math.round(100*h.getResources().getConfiguration().fontScale);
        layout.arrange(w,height-68,fs);drawHome();
        if(!focus.isEmpty()){
            index=layout.find(focus,wanted);focus="";wanted="";
        }
        index=Math.max(0,Math.min(index,total()-1));
        frame.render();
    }
    void show(String group,String child){
        if(group==null){index=0;focus="";wanted="";}
        else{focus=group;wanted=child==null?"":child;}
        h.mount();
    }
    void go(int target,boolean animate){
        if(frame==null)return;
        int n=Math.max(0,Math.min(target,total()-1));
        int delta=n-index;
        index=n;
        if(animate&&Math.abs(delta)==1)frame.settle(delta);
        else frame.render();
        dots.update();
        if(delta!=0)frame.announceForAccessibility(description());
    }
    String description(){
        if(index==0||index>=total())return "Home";
        Shelves.Page page=layout.pages.get(index-1);
        return layout.titles.get(page.key)+(page.count>1?", "+(page.index+1)+" of "+page.count:"");
    }
    final class Positions extends View{
        final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
        View back,next;
        Positions(View left,View right){super(h);back=left;next=right;}
        void update(){
            back.setVisibility(index==0?INVISIBLE:VISIBLE);
            next.setVisibility(index+1>=total()?INVISIBLE:VISIBLE);
            setTooltipText("Manage app pages");
            invalidate();
        }
        @Override public void onInitializeAccessibilityNodeInfo(AccessibilityNodeInfo node){
            super.onInitializeAccessibilityNodeInfo(node);
            node.setContentDescription("App pages. "+description()+", "+(index+1)+" of "+total()+". Open page list.");
        }
        @Override protected void onDraw(Canvas c){
            float y=getHeight()*.5f;
            int n=total(),show=Math.min(n,Math.max(3,Math.min(11,(getWidth()-h.dp(22))/h.dp(14))));
            int first=Math.max(0,Math.min(n-show,index-show/2));
            float step=h.dp(14),r=h.dp(2.6f),extra=h.dp(11);
            float x=getWidth()*.5f-(step*(show-1)+extra)*.5f;
            for(int i=first;i<first+show;i++){
                if(i==index){
                    paint.setColor(h.accent);c.drawRoundRect(x-r,y-r,x+extra+r,y+r,r,r,paint);x+=extra;
                }else{
                    paint.setColor(Art.blend(h.bg,h.accent,.49f));
                    float size=(i==first&&first>0||i==first+show-1&&first+show<n)?r*.6f:r;
                    c.drawCircle(x,y,size,paint);
                }
                x+=step;
            }
        }
    }
    final class Frame extends FrameLayout{
        float x,y,dx;long when;
        int side;
        boolean moving;
        View current,other;
        final int slop;
        Frame(){super(h);slop=ViewConfiguration.get(h).getScaledTouchSlop();setClickable(true);}
        @Override protected void onMeasure(int w,int ht){
            if(MeasureSpec.getMode(ht)==MeasureSpec.UNSPECIFIED)
                ht=MeasureSpec.makeMeasureSpec(getMinimumHeight(),MeasureSpec.EXACTLY);
            super.onMeasure(w,ht);
        }
        @Override protected void onSizeChanged(int w,int ht,int old,int previous){
            super.onSizeChanged(w,ht,old,previous);
            if(w>0&&ht>0&&(old!=w||ht!=previous))post(()->{if(this==frame)resize();});
        }
        View surface(int page){
            View v=page==0?welcome:sheet(layout.pages.get(page-1));
            if(v.getParent() instanceof ViewGroup)((ViewGroup)v.getParent()).removeView(v);
            v.animate().cancel();v.setTranslationX(0);v.setAlpha(1);return v;
        }
        void render(){
            cancel();
            if(current!=null)current.animate().cancel();
            removeAllViews();
            current=surface(index);
            addView(current,new FrameLayout.LayoutParams(Home.ALL,Home.ALL));
            dots.update();
        }
        void cancel(){
            if(other!=null){other.animate().cancel();removeView(other);other=null;}
            side=0;dx=0;moving=false;
        }
        @Override public boolean onInterceptTouchEvent(MotionEvent e){
            switch(e.getActionMasked()){
                case MotionEvent.ACTION_DOWN:
                    if(current!=null){current.animate().cancel();current.setTranslationX(0);}
                    cancel();x=e.getX();y=e.getY();when=e.getEventTime();return false;
                case MotionEvent.ACTION_MOVE:
                    if(moving)return true;
                    if(e.getPointerCount()!=1)return false;
                    float a=Math.abs(e.getX()-x);
                    if(a>slop&&a>1.3f*Math.abs(e.getY()-y)){
                        getParent().requestDisallowInterceptTouchEvent(true);
                        moving=true;drag(e.getX()-x);return true;
                    }
                    break;
            }
            return false;
        }
        @Override public boolean onTouchEvent(MotionEvent e){
            if(e.getActionMasked()==MotionEvent.ACTION_DOWN){x=e.getX();y=e.getY();when=e.getEventTime();return true;}
            if(e.getActionMasked()==MotionEvent.ACTION_MOVE){
                float d=e.getX()-x;
                if(moving||Math.abs(d)>slop&&Math.abs(d)>Math.abs(e.getY()-y)*1.3f){
                    getParent().requestDisallowInterceptTouchEvent(true);
                    moving=true;drag(d);
                }
            }else if(e.getActionMasked()==MotionEvent.ACTION_UP||e.getActionMasked()==MotionEvent.ACTION_CANCEL){
                getParent().requestDisallowInterceptTouchEvent(false);
                boolean enough=Math.abs(dx)>getWidth()*.21f||
                    Math.abs(dx)>h.dp(30)&&Math.abs(dx)*1000/(1+e.getEventTime()-when)>h.dp(400);
                if(e.getActionMasked()==MotionEvent.ACTION_UP&&moving&&enough&&side!=0)go(index+side,true);
                else{
                    cancel();current.animate().translationX(0).setDuration(150).start();
                }
            }
            return true;
        }
        void drag(float offset){
            int d=offset<0?1:-1;
            if(index+d<0||index+d>=total())d=0;
            if(side!=d){
                if(other!=null){removeView(other);other=null;}
                side=d;
                if(side!=0){
                    other=surface(index+side);
                    addView(other,new FrameLayout.LayoutParams(Home.ALL,Home.ALL));
                }
            }
            dx=Math.max(-getWidth(),Math.min(getWidth(),offset));
            current.setTranslationX(side==0?dx*.16f:dx);
            if(other!=null)other.setTranslationX(dx+side*getWidth());
        }
        void settle(int d){
            View old=current;
            if(side!=d||other==null){
                cancel();other=surface(index);other.setTranslationX(d*getWidth());
                addView(other,new FrameLayout.LayoutParams(Home.ALL,Home.ALL));
            }
            current=other;other=null;side=0;dx=0;moving=false;
            old.animate().translationX(-d*getWidth()).setDuration(185).withEndAction(()->{
                if(old!=current&&old!=other)removeView(old);
            }).start();
            current.animate().translationX(0).setDuration(185).start();
        }
    }
    View sheet(Shelves.Page page){
        LinearLayout l=h.col();LinearLayout bar=h.row();
        TextView title=h.label(layout.titles.get(page.key),24,h.fg,true);
        title.setLetterSpacing(-.026f);title.setSingleLine(true);title.setEllipsize(TextUtils.TruncateAt.END);
        title.setAccessibilityHeading(true);
        h.grow(bar,title);
        String part=page.count>1?(page.index+1)+" / "+page.count:layout.contents.get(page.key).size()+"";
        bar.addView(h.mono(part,13,h.sub),h.lp(Home.AUTO,44));h.space(bar,10);
        bar.addView(h.icon("Settings","Edit page",()->edit(page.key)),h.lp(44,44));
        l.addView(bar,h.lp(Home.ALL,52));h.space(l,8);
        if(page.icons.isEmpty()){
            l.addView(h.tile("Plus","Add apps","Choose shortcuts","Next",()->choose(page.key)),h.lp(Home.ALL,Home.AUTO));
        }else grid(l,page.icons,layout.columns,layout.rows,true);
        l.setOnLongClickListener(v->{edit(page.key);return true;});
        return l;
    }
    void grid(LinearLayout l,List<String> items,int cols,int rows,boolean stretch){
        for(int i=0;i<rows;i++){
            LinearLayout row=h.row();row.setGravity(TOP);
            for(int j=0;j<cols;j++){
                int pos=i*cols+j;
                if(pos>=items.size()){h.spacer(row);continue;}
                String id=items.get(pos);
                row.addView(cell(id),h.wt(stretch?Home.ALL:Home.AUTO,1));
            }
            LinearLayout.LayoutParams spec=h.lp(Home.ALL,stretch?0:Home.AUTO);
            if(stretch)spec.weight=1;
            l.addView(row,spec);
        }
    }
    View art(String id,int size,boolean mini){
        Item item=icons.get(id);
        if(layout.folder(id)){
            LinearLayout box=h.col();box.setGravity(CENTER);
            box.setBackground(h.shape(h.panel,16,h.line));
            List<String> contents=layout.contents.get(id);
            if(contents.isEmpty())box.addView(h.glyph("Folder",24,h.accent),h.lp(28,28));
            else for(int i=0;i<2;i++){
                LinearLayout line=h.row();
                for(int j=0;j<2;j++){
                    int p=2*i+j;
                    int dim=(size-10)/2;
                    if(j==1)h.space(line,1);
                    line.addView(p<contents.size()?art(contents.get(p),dim,true):new Space(h),h.lp(dim,dim));
                }
                box.addView(line,h.lp(Home.AUTO,Home.AUTO));
                if(i==0)h.space(box,1);
            }
            return box;
        }
        if(item==null)return h.glyph("Apps",size/2,h.accent);
        if(item.entry==null){
            View v=h.glyph(item.glyph,mini?size*3/4:25,h.accent);
            v.setBackground(h.shape(h.panel,mini?5:16,mini?0:h.line));return v;
        }
        ImageView image=new ImageView(h);
        image.setScaleType(ImageView.ScaleType.FIT_CENTER);image.clearColorFilter();
        h.library.load(image,item.entry,h.generation);
        return image;
    }
    View cell(String id){
        boolean folder=layout.folder(id);
        String name=folder?layout.titles.get(id):icons.get(id).label;
        LinearLayout box=h.col();box.setGravity(CENTER);h.pad(box,2,2);
        int size=h.width()<345?43:48;
        box.addView(art(id,size,false),h.lp(size,size));h.space(box,6);
        TextView t=h.label(name,12,h.fg,false);t.setGravity(TOP|CENTER_HORIZONTAL);
        t.setLines(2);t.setEllipsize(TextUtils.TruncateAt.END);h.add(box,t);
        h.button(box,folder?name+" folder":name,0,15,0,()->{
            if(folder)folder(id);else icons.get(id).action.run();
        });
        Library.Entry entry=folder?null:icons.get(id).entry;
        box.setOnLongClickListener(v->{
            if(folder)edit(id);else if(entry!=null)h.options.show(entry);else move(id);
            return true;
        });
        if(entry==null)box.setTooltipText(folder?"Hold to edit folder":name+" · Hold to move");
        return box;
    }
    void folder(String key){
        if(!layout.folder(key)){show(null,"");return;}
        h.screen("folder",()->show(key,null));
        h.heading(layout.titles.get(key),"Settings","Edit folder",()->edit(key));
        List<String> items=layout.contents.get(key);
        if(!items.isEmpty()){
            int cols=Math.max(2,Math.min(5,layout.columns));
            grid(h.body,items,cols,(items.size()+cols-1)/cols,false);
            h.gap(18);
        }
        h.add(h.pill("Add apps",false,()->choose(key)));
    }
    void save(){
        h.prefs.edit().putString(KEY,layout.save()).apply();
        layout.arrange(Math.max(220,h.width()-2*h.side),Math.max(150,h.height()-436),
            Math.round(100*h.getResources().getConfiguration().fontScale));
    }
    void drawHome(){
        if(homeArea==null||layout==null)return;
        homeArea.removeAllViews();
        if(layout.home.isEmpty())return;
        LinearLayout grid=h.col();
        int n=layout.homeColumns;
        for(int pos=0;pos<layout.home.size();){
            LinearLayout row=h.row();row.setGravity(TOP);
            for(int i=0;i<n;i++){
                if(pos>=layout.home.size()){h.spacer(row);continue;}
                String id=layout.home.get(pos++);
                View v=cell(id);
                if(layout.folder(id)||icons.get(id).entry==null){
                    v.setOnLongClickListener(item->{homeShortcut(id);return true;});
                    v.setTooltipText(homeLabel(id)+" · Hold to arrange or remove");
                }
                row.addView(v,h.wt(Home.AUTO,1));
            }
            h.add(grid,row);h.space(grid,7);
        }
        ScrollView viewport=new ScrollView(h);
        viewport.setOverScrollMode(View.OVER_SCROLL_IF_CONTENT_SCROLLS);viewport.setNestedScrollingEnabled(true);
        viewport.addView(grid,new FrameLayout.LayoutParams(Home.ALL,Home.AUTO));
        FrameLayout.LayoutParams area=new FrameLayout.LayoutParams(Home.ALL,Home.AUTO,BOTTOM);
        area.bottomMargin=h.dp(4);homeArea.addView(viewport,area);
    }
    String homeLabel(String id){
        if(layout.folder(id))return layout.titles.get(id);
        Item item=icons.get(id);return item==null?"Unavailable":item.label;
    }
    void pinOption(String id){
        if(layout==null||!layout.folder(id)&&!icons.containsKey(id))return;
        boolean pinned=layout.home.contains(id);
        h.option(pinned?"Close":"Home",pinned?"Remove from Home":"Add to Home",
            pinned?"Keep it on its app page":"Keep a shortcut on the first screen",()->{
                if(pinned)layout.home.remove(id);
                else{
                    if(layout.home.size()>=layout.limit){h.note("Remove a Home shortcut first.");homeEditor();return;}
                    layout.pin(id);
                }
                save();h.home();
            });
    }
    void pinRoutine(String key){
        if(!key.matches("[a-f0-9-]{36}"))return;
        String id="routine."+key;
        for(Routines.Saved entry:h.auku.routines.saved())if(key.equals(entry.id)){
            h.screen("pinRoutine",h.auku.routines::preview);h.heading("Home shortcut");
            h.add(h.label(entry.title,24,h.fg,true));h.gap(12);
            h.hint("Opening the shortcut checks the apps and shows the steps. Tap Run routine to start.");h.gap(17);
            try{
                Shelves current=new Shelves(h.auku.packageProgram("Pages"),h.prefs.getString(KEY,""));
                boolean pinned=current.home.contains(id);
                h.add(h.pill(pinned?"Remove from Home":"Add to Home",true,()->{
                    try{
                        Shelves local=new Shelves(h.auku.packageProgram("Pages"),h.prefs.getString(KEY,""));
                        local.origin.put(id,"nu");
                        if(pinned)local.home.remove(id);else local.pin(id);
                        h.prefs.edit().putString(KEY,local.save()).apply();h.home();
                    }catch(RuntimeException issue){h.note("Check the available Home shortcut positions.");}
                }));
            }catch(RuntimeException issue){h.note("Refresh Home and try again.");}
            return;
        }
        h.note("Save the routine first.");
    }
    void pinLauncher(Library.Entry e){
        String id=e.component.flattenToString();
        if(layout!=null&&icons.containsKey(id)){pinOption(id);return;}
        // The drawer can finish a refresh before Home is mounted. Preserve
        // all other saved entries until a full launcher inventory is ready.
        try{
            Shelves local=new Shelves(h.auku.packageProgram("Pages"),h.prefs.getString(KEY,""));
            local.origin.put(id,"more");
            boolean pinned=local.home.contains(id);
            h.option(pinned?"Close":"Home",pinned?"Remove from Home":"Add to Home","Keep the app in All apps",()->{
                if(pinned)local.home.remove(id);
                else if(local.home.size()>=local.limit){h.note("Remove a Home shortcut first.");h.home();return;}
                else local.pin(id);
                h.prefs.edit().putString(KEY,local.save()).apply();h.home();
            });
        }catch(RuntimeException missing){h.note("Open Home to refresh shortcuts.");}
    }
    void homeShortcut(String id){
        if(layout==null||!layout.home.contains(id)){h.home();return;}
        h.screen("homeShortcut",this::homeEditor);h.heading("Home shortcut");
        LinearLayout row=h.row();row.addView(art(id,52,false),h.lp(52,52));h.space(row,16);
        h.grow(row,h.label(homeLabel(id),22,h.fg,true));h.add(row);h.gap(12);
        int current=layout.home.indexOf(id);
        h.hint("Position "+(current+1)+" of "+layout.home.size()+" on Home");h.gap(14);
        if(current>0)h.option("Previous","Move earlier","Towards the first position",()->{
            layout.shift(id,-1);save();homeEditor();
        });
        if(current+1<layout.home.size())h.option("Next","Move later","Towards the last position",()->{
            layout.shift(id,1);save();homeEditor();
        });
        if(layout.folder(id))h.option("Folder","Edit folder","Change its apps or name",()->edit(id));
        pinOption(id);
        h.option("Apps","Home shortcuts","Add and arrange shortcuts",this::homeEditor);
    }
    void homeEditor(){
        if(layout==null||layout.pages.isEmpty()){h.note("Preparing shortcuts…");h.home();return;}
        h.screen("homePins",h::home);h.heading("Home shortcuts");
        int count=layout.home.size();
        h.hint(count+" of "+layout.limit+" positions used. A shortcut also stays on its app page.");
        h.gap(18);
        if(count<layout.limit)h.add(h.pill("Add shortcuts",true,()->choose(null)));
        if(count>0){
            h.section("On Home");
            for(String id:layout.home){
                LinearLayout row=h.row();h.pad(row,4,9);
                row.addView(art(id,38,false),h.lp(40,40));h.space(row,14);
                h.grow(row,h.label(homeLabel(id),16,h.fg,true));
                row.addView(h.glyph("Next",17,h.accent),h.lp(32,38));
                h.button(row,"Arrange "+homeLabel(id),0,15,0,()->homeShortcut(id));h.add(row);
            }
        }
        h.gap(13);h.option("Apps","App pages","Organize apps and folders",this::overview);
        h.gap(10);h.add(h.pill("Done",false,h::home));
    }
    void openFirst(){
        if(layout==null||layout.pages.isEmpty()){show("nu",null);return;}
        show(layout.pages.get(0).key,null);
    }
    void overview(){
        if(layout==null||layout.pages.isEmpty()){
            if(failed){h.note("Couldn’t load app pages. Try All apps.");h.library.open(false,"");}
            else{h.note("Preparing pages…");openFirst();}
            return;
        }
        h.screen("pages",()->show(null,null));
        h.heading("App pages","Plus","New page",()->create(null,null));
        h.hint("Swipe left on Home to browse pages. Hold an app to move it or make a folder.");h.gap(16);
        h.option("Home","Home","Clock and shortcuts",()->show(null,null));
        h.option("Plus","Home shortcuts","Pin apps to your first screen",this::homeEditor);
        for(String group:layout.titles.keySet()){
            if(layout.folder(group))continue;
            List<String> list=layout.contents.get(group);
            if(list.isEmpty()&&layout.defaults.containsKey(group))continue;
            LinearLayout row=h.row();h.pad(row,0,8);
            LinearLayout info=h.col();
            String label=layout.titles.get(group);
            h.add(info,h.label(label,18,h.fg,true));h.space(info,4);
            int pages=Math.max(1,(list.size()+layout.columns*layout.rows-1)/(layout.columns*layout.rows));
            String detail=list.size()+" "+(list.size()==1?"item":"items");
            if(pages>1)detail+="  ·  "+pages+" pages";
            h.add(info,h.label(detail,13,h.sub,false));h.grow(row,info);
            LinearLayout preview=h.row();
            for(int j=0;j<Math.min(h.width()<360?2:3,list.size());j++){
                String key=list.get(j);
                preview.addView(layout.folder(key)?h.glyph("Folder",20,h.accent):art(key,26,true),h.lp(26,26));h.space(preview,4);
            }
            row.addView(preview,h.lp(Home.AUTO,40));h.space(row,5);
            h.button(row,"Open "+label,0,16,0,()->show(group,null));
            LinearLayout line=h.row();h.grow(line,row);h.space(line,6);
            line.addView(h.icon("Settings","Edit "+label,()->edit(group)),h.lp(44,44));
            h.add(line);h.rule(h.body);
        }
        h.gap(19);
        h.add(h.pill("New page",true,()->create(null,null)));h.gap(9);
        h.add(h.pill("Restore automatic groups",false,()->h.ask("Restore automatic groups?",
            "This clears Home shortcuts, page names, folders and custom positions. Your apps, files and Games choices stay in place.",
            "Restore",()->{h.prefs.edit().remove(KEY).apply();layout=null;index=0;h.home();})));
    }
    void after(String dest,String child){
        if(layout.folder(dest))folder(dest);else show(dest,child);
    }
    void edit(String key){
        boolean folder=layout.folder(key);
        h.screen("pageEdit",()->after(key,null));
        h.heading(folder?"Edit folder":"Edit page");
        h.add(h.label(layout.titles.get(key),25,h.fg,true));h.gap(12);
        h.option("Plus","Add apps","Select one or more shortcuts",()->choose(key));
        if(!folder)h.option("Folder","New folder","Keep related apps together",()->create(key,null));
        if(folder)pinOption(key);
        if(folder)h.option("Arrow","Move folder",layout.titles.get(layout.parent.get(key)),()->move(key));
        h.option("Studio","Rename",layout.titles.get(key),()->name(key,null,null));
        h.option("Apps","All pages","View or create pages",this::overview);
        if(!layout.defaults.containsKey(key)){
            h.section("Layout");
            String title=folder?"Remove folder":"Remove page";
            String consequence=folder?"The shortcuts return to the parent page.":"Shortcuts return to automatic groups. Folders move to More apps.";
            h.option("Close",title,consequence,()->h.ask(title+"?",consequence+" Your apps and files stay on the phone.","Remove",()->{
                String next=layout.parent.get(key);layout.remove(key);save();show(next,null);
            }));
        }
    }
    void create(String parent,String id){name(null,parent,id);}
    void name(String key,String parent,String id){
        boolean rename=key!=null;
        boolean folder=rename?layout.folder(key):parent!=null;
        h.screen("pageName",()->{
            if(rename)edit(key);else if(id!=null)move(id);else if(parent!=null)edit(parent);else overview();
        });
        h.heading((rename?"Rename ":"New ")+(folder?"folder":"page"));
        EditText input=h.field(rename?layout.titles.get(key):"",folder?"Folder name":"Page name",false,64);
        h.add(input);h.gap(10);
        TextView message=h.label(id==null?"Up to 32 characters":"Move "+(layout.folder(id)?layout.titles.get(id):icons.get(id).label)+" here.",14,h.sub,false);
        h.add(message);h.gap(20);
        Runnable accept=()->{
            try{
                String val=input.getText().toString();
                String k=rename?key:layout.add(val,parent);
                if(rename)layout.rename(k,val);
                if(id!=null)layout.place(id,k);
                h.hide();save();
                if(rename||id!=null)after(k,id);
                else choose(k);
            }catch(IllegalArgumentException ex){message.setText(ex.getMessage());}
        };
        h.pair("Cancel",h::back,rename?"Save":id==null?"Create":"Move",accept);
        input.setOnEditorActionListener((v,a,event)->{accept.run();return true;});
        if(rename)input.selectAll();h.keyboard(input);
    }
    void move(String id){
        boolean folder=layout.folder(id);
        String src=layout.where(id);
        String label=folder?layout.titles.get(id):icons.get(id).label;
        h.screen("move",()->after(src,id));h.heading(folder?"Move folder":"Move app");
        h.add(h.label(label,24,h.fg,true));h.gap(7);h.hint("In "+layout.titles.get(src));h.gap(12);
        pinOption(id);
        if(!folder)h.option("Folder","New folder","Group apps on "+layout.titles.get(layout.group(src)),()->create(layout.group(src),id));
        h.option("Plus","New page","Start a separate page",()->create(null,id));
        if(!folder&&layout.moves.containsKey(id))h.option("Switch","Use automatic group",layout.titles.get(layout.origin.get(id)),()->{
            layout.moves.remove(id);save();show(layout.origin.get(id),id);
        });
        for(boolean dirs:new boolean[]{true,false}){
            if(dirs&&(folder||layout.parent.isEmpty()))continue;
            h.section(dirs?"Folders":"Pages");
            for(String k:layout.titles.keySet()){
                if(layout.folder(k)!=dirs||k.equals(src))continue;
                h.option(dirs?"Folder":"Apps",layout.titles.get(k),
                    dirs?layout.titles.get(layout.parent.get(k)):layout.contents.get(k).size()+" items",()->{
                        layout.place(id,k);save();after(k,id);
                    });
            }
        }
    }
    void choose(String destination){
        final boolean pin=destination==null;
        String label=pin?"Home":layout.titles.get(destination);
        String prompt=pin?"Add up to "+(layout.limit-layout.home.size())+" shortcuts to Home":"Move shortcuts to "+label;
        h.screen("addApps",()->{if(pin)homeEditor();else after(destination,null);});
        h.heading(pin?"Add to Home":"Add apps");
        TextView hint=h.label(prompt,15,h.sub,false);h.add(hint);h.gap(13);
        EditText text=h.field("","Filter apps",false,80);h.add(text);h.gap(10);
        final Set<String> selected=new LinkedHashSet<>();
        final List<Item> entries=new ArrayList<>();
        for(Item item:icons.values())if(pin?!layout.home.contains(item.id):!destination.equals(layout.where(item.id)))entries.add(item);
        if(pin)for(String id:layout.parent.keySet())if(!layout.home.contains(id))
            entries.add(new Item(id,layout.titles.get(id),"Folder",null,()->folder(id)));
        Collections.sort(entries,(x,y)->x.label.compareToIgnoreCase(y.label));
        final List<Item> filtered=new ArrayList<>(entries);
        TextView apply=h.pill("Choose apps",true,()->{
            if(selected.isEmpty())return;
            if(pin){
                if(layout.home.size()+selected.size()>layout.limit)return;
                for(String id:selected)layout.pin(id);
                save();h.home();return;
            }
            for(String id:selected)layout.place(id,destination);
            save();after(destination,selected.iterator().next());
        });
        apply.setEnabled(false);apply.setAlpha(.55f);h.add(apply);h.gap(8);
        ListView list=new ListView(h);list.setDivider(new ColorDrawable(h.line));list.setDividerHeight(1);
        list.setSelector(new ColorDrawable(0));list.setVerticalScrollBarEnabled(false);
        list.setNestedScrollingEnabled(true);
        BaseAdapter adapter=new BaseAdapter(){
            public int getCount(){return filtered.size();}
            public Item getItem(int i){return filtered.get(i);}
            public long getItemId(int i){return i;}
            public View getView(int i,View unused,ViewGroup p){
                Item a=getItem(i);
                LinearLayout row=h.row();h.pad(row,4,8);
                row.addView(art(a.id,36,false),h.lp(38,38));h.space(row,12);
                LinearLayout info=h.col();h.add(info,h.label(a.label,16,h.fg,true));h.space(info,4);
                h.add(info,h.label(layout.titles.get(layout.where(a.id)),13,h.sub,false));h.grow(row,info);
                boolean on=selected.contains(a.id);
                View mark=on?h.glyph("Check",20,h.bg):new View(h);
                mark.setBackground(h.shape(on?h.accent:h.panel,19,h.line));row.addView(mark,h.lp(32,32));
                row.setContentDescription(a.label+(on?", selected":", available"));
                return row;
            }
        };
        list.setAdapter(adapter);
        list.setOnItemClickListener((v,row,pos,n)->{
            String id=filtered.get(pos).id;
            if(pin&&!selected.contains(id)&&layout.home.size()+selected.size()>=layout.limit){
                h.note("All Home positions selected.");return;
            }
            if(!selected.add(id))selected.remove(id);
            apply.setEnabled(!selected.isEmpty());apply.setAlpha(selected.isEmpty()?.55f:1f);
            apply.setText(selected.isEmpty()?"Choose apps":(pin?"Add ":"Move ")+selected.size()+(selected.size()==1?" app":" apps"));
            apply.setContentDescription(apply.getText());adapter.notifyDataSetChanged();
        });
        h.edits(text,s->{
            filtered.clear();String q=Library.lower(s);
            for(Item e:entries)if(Library.lower(e.label).contains(q)||Library.lower(e.id).contains(q))filtered.add(e);
            hint.setText(filtered.isEmpty()?"No matching apps":prompt);
            adapter.notifyDataSetChanged();list.setSelection(0);
        });
        if(h.height()>=460){
            h.scroll.removeView(h.body);h.root.removeView(h.scroll);h.root.addView(h.body,new FrameLayout.LayoutParams(Home.ALL,Home.ALL));
            LinearLayout.LayoutParams lp=h.lp(Home.ALL,0);lp.weight=1;h.body.addView(list,lp);
        }else h.body.addView(list,h.lp(Home.ALL,280));
    }
}
