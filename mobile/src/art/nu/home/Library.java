// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.text.TextUtils;
import android.view.*;
import android.widget.*;
import java.util.*;

final class Library {
    final Home h;
    final PackageManager pm;
    String term="";
    boolean games,projects;
    GridView visibleGrid;
    List<Entry> all=new ArrayList<>();
    static final Set<String> GAMES=new HashSet<>(Arrays.asList(
        Home.VOLT,Home.GLOBE
    ));
    final android.util.LruCache<String,Drawable.ConstantState> icons=new android.util.LruCache<>(96);
    View dock(String id,View fallback){
        if(id==null)return fallback;
        FrameLayout wrap=new FrameLayout(h);
        wrap.addView(fallback,new FrameLayout.LayoutParams(Home.ALL,Home.ALL));
        int token=h.generation;
        h.packages.execute(()->{
            try{
                Intent intent=pm.getLaunchIntentForPackage(id);
                if(intent==null||intent.getComponent()==null)return;
                Drawable icon=pm.getActivityIcon(intent.getComponent());
                if(icon==null)return;
                h.main.post(()->{
                    if(token!=h.generation||h.isDestroyed())return;
                    ImageView original=new ImageView(h);
                    original.setImageDrawable(icon);original.setScaleType(ImageView.ScaleType.FIT_CENTER);
                    wrap.removeAllViews();wrap.addView(original,new FrameLayout.LayoutParams(Home.ALL,Home.ALL));
                });
            }catch(PackageManager.NameNotFoundException|RuntimeException missing){/* Use the system shortcut. */}
        });
        return wrap;
    }
    void load(ImageView image,Entry e,int token){
        image.setTag(e);String name=e.component.flattenToString();
        Drawable.ConstantState cached=icons.get(name);
        if(cached!=null)image.setImageDrawable(cached.newDrawable(h.getResources()));
        else{
            image.setImageDrawable(pm.getDefaultActivityIcon());
            h.packages.execute(()->{
                try{
                    Drawable icon=e.info.loadIcon(pm);
                    if(icon==null)return;
                    h.main.post(()->{
                        if(token!=h.generation)return;
                        if(icon.getConstantState()!=null)icons.put(name,icon.getConstantState());
                        if(image.getTag()==e)image.setImageDrawable(icon);
                    });
                }catch(RuntimeException ignored){}
            });
        }
    }
    Library(Home h){
        this.h=h;pm=h.getPackageManager();
    }
    static String clean(CharSequence text){
        return text.toString().replaceAll("[\\p{Cc}\\p{Cf}]"," ").trim().replaceAll(" +"," ");
    }
    static String lower(String s){return s.trim().toLowerCase(Locale.ROOT);}
    static final class Entry {
        ResolveInfo info;
        String id,title;
        ComponentName component;
        boolean ordinaryGame;
        Entry(ResolveInfo r,PackageManager pm){
            info=r;id=r.activityInfo.packageName;component=new ComponentName(id,r.activityInfo.name);
            title=clean(r.loadLabel(pm));
            if(title.isEmpty())title=id;
            if(title.length()>96)title=title.substring(0,96);
            ordinaryGame=GAMES.contains(id)||r.activityInfo.applicationInfo.category==ApplicationInfo.CATEGORY_GAME;
            if(id.toLowerCase(Locale.ROOT).matches(".*\\.(?:qa|foundingqa|doggyqa|devicetest|securitytests|test)(\\..*)?"))ordinaryGame=false;
        }
    }
    boolean isGame(Entry e){return h.prefs.getBoolean("game."+e.component.flattenToShortString(),e.ordinaryGame);}
    List<Entry> launchers(){
        Intent ask=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        Set<ComponentName> unique=new HashSet<>();List<Entry> entries=new ArrayList<>();
        for(ResolveInfo r:pm.queryIntentActivities(ask,0)){
            try{
                if(r.activityInfo==null||!r.activityInfo.exported||r.activityInfo.packageName.equals(h.getPackageName()))continue;
                Entry e=new Entry(r,pm);if(unique.add(e.component))entries.add(e);
            }catch(RuntimeException ignored){}
        }
        Collections.sort(entries,(x,y)->x.title.compareToIgnoreCase(y.title));
        return entries;
    }
    static int unique(List<String> labels,String key){
        if(key.isEmpty())return -1;
        int result=-1;
        for(int i=0;i<labels.size();i++)if(key.equals(Command.appKey(labels.get(i)))){
            if(result!=-1)return -2;
            result=i;
        }
        return result;
    }
    void direct(String phrase){
        String name=phrase.replaceFirst("(?i)^the +","").replaceFirst("(?i) +app$","").trim();
        if(name.isEmpty()||name.length()>84){open(false,"");return;}
        String key=Command.appKey(name);
        String action=(String)h.auku.decision(1,key).get(0);
        if(!action.equals("find")){h.auku.buttonAction(action);return;}
        final int token=h.generation;
        h.auku.quick.execute(()->{
            try{
                List<Entry> options=launchers();
                ArrayList<String> labels=new ArrayList<>(options.size());
                for(Entry item:options)labels.add(item.title);
                int i=unique(labels,key);
                h.main.post(()->{
                    if(token!=h.generation||h.isDestroyed()||h.paused)return;
                    if(i>=0)launch(options.get(i));
                    else{open(false,name);h.note(i==-2?"Several apps match. Choose one.":"Choose a matching app.");}
                });
            }catch(RuntimeException ex){
                h.main.post(()->{if(token==h.generation&&!h.isDestroyed()&&!h.paused)open(false,name);});
            }
        });
    }
    void launch(Entry e){
        if(!h.genuineTool(e.id)||e.id.equals(Home.GUARD)&&!h.ownGuard()||Arrays.asList(Home.VOLT,Home.GLOBE,Home.SYNTH,Home.OIDAR).contains(e.id)&&!h.installedEdition(e.id)){
            h.note("Check the app signature first.");return;
        }
        boolean ok=h.start(Intent.makeMainActivity(e.component).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED));
        if(!ok)h.note("Android could not open this app");
    }
    void open(boolean filter,String query){open(filter,query,false);}
    void open(boolean filter,String query,boolean own){
        games=filter;term=query;projects=filter&&own;
        h.screen(filter?"games":"apps",h::home);
        int token=h.generation;
        // A single scrolling grid keeps the search field and filters in reach.
        if(h.height()>=440){
            h.scroll.removeView(h.body);
            h.root.removeView(h.scroll);
            h.root.addView(h.body,new FrameLayout.LayoutParams(Home.ALL,Home.ALL));
        }
        h.heading(filter?"Games":"All apps",filter?"Apps":"Games",filter?"All apps":"Games",()->open(!filter,""));
        EditText search=h.field(query,filter?"Search games":"Search apps",false,90);
        h.add(search);h.gap(12);
        TextView info=h.label(filter?"Reading game shortcuts…":"Reading app shortcuts…",13,h.sub,false);
        if(filter){
            LinearLayout choices=h.row();
            h.grow(choices,h.pill("All games",!projects,()->open(true,term,false)));h.space(choices,10);
            h.grow(choices,h.pill("My projects",projects,()->open(true,term,true)));
            h.add(choices);h.gap(14);
        }
        if((h.height()>=664||h.height()<440)&&query.isEmpty()&&
            (h.installedEdition(Home.VOLT)||h.installedEdition(Home.GLOBE)||h.installedEdition(Home.SYNTH)||h.installedEdition(Home.OIDAR)||h.installedEdition(Home.FILES)||h.installedEdition(Home.CREATE))){
            if(filter){
                LinearLayout featured=h.row();
                for(String[] item:new String[][]{{"Volt","Yolk Volt",Home.VOLT},{"Globe","Paradise Globe",Home.GLOBE}}){
                    if(!h.installedEdition(item[2]))continue;
                    if(featured.getChildCount()>0)h.space(featured,9);
                    LinearLayout card=h.row();h.pad(card,10,7);card.setMinimumHeight(h.dp(56));
                    card.addView(h.glyph(item[0],21,h.accent),h.lp(25,29));h.space(card,7);
                    h.grow(card,h.label(item[1],14,h.fg,true));
                    h.button(card,"nu_ "+item[1],h.panel,17,h.line,()->h.edition(item[2]));h.grow(featured,card);
                    h.options.bind(card,item[2]);
                }
                if(featured.getChildCount()>0){h.add(featured);h.gap(12);}
            }else{
                h.add(h.tile("Apps","nu_ apps","Games, Oidar, Files, Create and Firefox","Next",h::editions));h.gap(4);
            }
        }
        LinearLayout controls=h.row();h.grow(controls,info);
        if(!filter){
            TextView pages=h.label("Pages",14,h.fg,true);pages.setGravity(Gravity.CENTER);
            h.button(pages,"Browse app pages",h.panel,22,h.line,h.pages::openFirst);
            controls.addView(pages,h.lp(82,42));
        }
        h.add(controls);h.gap(7);
        // Keep only the visible app rows alive even on devices with hundreds of apps.
        GridView grid=new GridView(h);visibleGrid=grid;grid.setVerticalScrollBarEnabled(false);
        int columns=Math.max(3,Math.min(6,(h.width()-h.side*2)/82));
        grid.setNumColumns(columns);grid.setVerticalSpacing(h.dp(8));
        grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);
        grid.setGravity(Gravity.CENTER);
        grid.setSelector(new ColorDrawable(Color.TRANSPARENT));grid.setNestedScrollingEnabled(true);
        Entries adapter=new Entries(token);
        grid.setAdapter(adapter);
        LinearLayout.LayoutParams spec=h.lp(Home.ALL,0);spec.weight=1;
        grid.setMinimumHeight(h.dp(152));h.body.addView(grid,spec);
        grid.setOnItemClickListener((v,row,position,id)->launch(adapter.getItem(position)));
        grid.setOnItemLongClickListener((v,row,position,id)->{
            if(position>=0&&position<adapter.getCount())h.options.show(adapter.getItem(position));
            return true;
        });
        Runnable refresh=()->{
            String q=lower(term),key=Command.appKey(q);adapter.items.clear();
            for(Entry e:all)if((!filter||isGame(e))&&(!projects||GAMES.contains(e.id))&&(lower(e.title).contains(q)||lower(e.id).contains(q)||!key.isEmpty()&&Command.appKey(e.title).contains(key)))adapter.items.add(e);
            adapter.notifyDataSetChanged();grid.setSelection(0);
            int size=adapter.getCount();
            info.setText(size==0?(filter?"No matches. Hold an app in All apps to add it.":"No matching apps"):
                size+" shortcuts  ·  Hold for options");
        };
        h.edits(search,s->{term=s;refresh.run();});
        search.setOnEditorActionListener((v,action,key)->{
            h.hide();if(adapter.getCount()==1)launch(adapter.getItem(0));return true;
        });
        h.packages.execute(()->{
            List<Entry> entries=launchers();
            h.main.post(()->{if(h.generation!=token)return;all=entries;refresh.run();});
        });
        if(!query.isEmpty())refresh.run();
    }
    void organise(Entry e){
        boolean filter=games,is=isGame(e);
        String idKey=e.component.flattenToString();
        h.screen("shortcut",()->open(filter,term,projects));h.heading("Organise shortcut");
        h.add(h.label(e.title,24,h.fg,true));h.gap(6);h.hint(e.id);h.gap(18);
        h.pages.pinLauncher(e);
        if(h.pages.layout!=null&&h.pages.icons.containsKey(idKey))
            h.option("Apps","Move to page or folder","Organise your Home screens",()->h.pages.move(idKey));
        h.option("Games",is?"Remove from Games":"Add to Games","Your app and files stay on the phone.",()->{
            h.prefs.edit().putBoolean("game."+e.component.flattenToShortString(),!is).apply();open(filter,term,projects);
        });
    }
    final class Entries extends BaseAdapter {
        final int token;
        final List<Entry> items=new ArrayList<>();
        Entries(int token){
            this.token=token;
        }
        public int getCount(){return items.size();}
        public Entry getItem(int i){return items.get(i);}
        public long getItemId(int i){return i;}
        public View getView(int i,View reusable,ViewGroup parent){
            Entry e=getItem(i);
            LinearLayout holder;ImageView image;TextView caption;
            if(reusable!=null){
                holder=(LinearLayout)reusable;image=(ImageView)holder.getChildAt(0);caption=(TextView)holder.getChildAt(2);
            }else{
                holder=h.col();holder.setGravity(Gravity.TOP|Gravity.CENTER_HORIZONTAL);h.pad(holder,2,7);
                image=new ImageView(h);image.setScaleType(ImageView.ScaleType.FIT_CENTER);image.clearColorFilter();
                holder.addView(image,h.lp(50,50));h.space(holder,7);
                caption=h.label("",12,h.fg,false);caption.setGravity(Gravity.TOP|Gravity.CENTER_HORIZONTAL);
                caption.setLines(2);caption.setEllipsize(TextUtils.TruncateAt.END);h.add(holder,caption);
            }
            caption.setText(e.title);holder.setContentDescription(e.title);
            load(image,e,token);
            return holder;
        }
    }
}
