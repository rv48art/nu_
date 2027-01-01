// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.portal;

import android.app.Dialog;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import art.nu.policy.Vpn;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.os.Build;
import android.text.*;
import android.util.LruCache;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.util.*;
import java.util.concurrent.*;

/**
 * A device-side picker. Linux can ask to show one of five views. It cannot
 * supply an Android component, extras, search text or a launch command.
 */
final class Apps {
    private static final String[] MODES={"AUKU","GUARD","OIDAR"};
    private static final String[] TITLES={"auku_","nu_ Guard","Oidar"};
    private static final String[] PACKAGES={"art.nu.home","art.nu.guard","art.nu.oidar"};
    // Game category fallback for the two nu_ demo package names.
    private static final Set<String> PROJECTS=new HashSet<>(Arrays.asList(
        "art.nu.yolk","art.nu.globe"
    ));
    private static final int FILL=-1,WRAP=-2,INK=Color.WHITE,SUB=0xffb7b7bf,PANEL=0xff19191c;
    private final Portal owner;
    private final NuType fonts;
    private final PackageManager pm;
    private final SharedPreferences choices;
    private volatile Sheet current;

    Apps(Portal activity){
        owner=activity;fonts=NuType.get(owner);
        pm=owner.getPackageManager();
        choices=owner.getSharedPreferences("portal-games",Context.MODE_PRIVATE);
    }
    void show(String mode){
        int selected=Arrays.asList(MODES).indexOf(mode);
        if(selected<0&&!"ALL".equals(mode)&&!"GAMES".equals(mode))return;
        if(current!=null||owner.isFinishing()||owner.isDestroyed())return;
        current=new Sheet(selected,"GAMES".equals(mode));
        current.open();
    }
    void dismiss(){
        if(current!=null)current.close();
    }
    boolean showing(){return current!=null;}
    int count(boolean games){
        Sheet s=current;
        if(s==null)return 0;
        if(!games)return s.entries.size();
        int n=0;
        for(Entry item:s.entries)if(item.game)n++;
        return n;
    }
    boolean available(String mode){
        Sheet s=current;
        int i=Arrays.asList(MODES).indexOf(mode);
        return s!=null&&i>=0&&s.ready&&s.favorites[i]!=null;
    }

    private boolean trusted(String pkg){
        return pm.checkSignatures(owner.getPackageName(),pkg)==PackageManager.SIGNATURE_MATCH;
    }
    static final class Entry {
        final ResolveInfo info;
        final ComponentName component;
        final String title,key;
        final boolean byDefault;
        boolean game;
        Entry(ResolveInfo info,PackageManager pm,SharedPreferences choices){
            this.info=info;
            ActivityInfo a=info.activityInfo;
            component=new ComponentName(a.packageName,a.name);
            String label=a.packageName;
            try{
                String name=info.loadLabel(pm).toString().replaceAll("[\\p{Cc}\\p{Cf}]"," ").trim().replaceAll("\\s+"," ");
                if(!name.isEmpty())label=name.substring(0,Math.min(96,name.length()));
            }catch(RuntimeException ignored){}
            title=label;
            key=(label+" "+a.packageName).toLowerCase(Locale.ROOT);
            ApplicationInfo app=a.applicationInfo;
            byDefault=PROJECTS.contains(a.packageName)||app.category==ApplicationInfo.CATEGORY_GAME||
                (app.flags&ApplicationInfo.FLAG_IS_GAME)!=0;
            game=choices.getBoolean(component.flattenToString(),byDefault);
        }
    }
    static List<Entry> readApps(Context owner){
        PackageManager pm=owner.getPackageManager();
        SharedPreferences choices=owner.getSharedPreferences("portal-games",Context.MODE_PRIVATE);
        Intent main=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        Set<ComponentName> seen=new HashSet<>();
        List<Entry> items=new ArrayList<>();
        for(ResolveInfo info:pm.queryIntentActivities(main,0)){
            if(Thread.currentThread().isInterrupted())break;
            ActivityInfo a=info.activityInfo;
            if(a==null||!a.exported||owner.getPackageName().equals(a.packageName))continue;
            if(a.permission!=null&&owner.checkSelfPermission(a.permission)!=PackageManager.PERMISSION_GRANTED)continue;
            if(!seen.add(new ComponentName(a.packageName,a.name)))continue;
            items.add(new Entry(info,pm,choices));
        }
        items.sort((a,b)->a.title.compareToIgnoreCase(b.title));
        return items;
    }

    private int dp(int value){return Math.round(value*owner.getResources().getDisplayMetrics().density);}
    private LinearLayout stack(boolean horizontal){
        LinearLayout l=new LinearLayout(owner);
        l.setOrientation(horizontal?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER);
        return l;
    }
    private GradientDrawable surface(int fill,int radius){
        GradientDrawable bg=new GradientDrawable();
        bg.setColor(fill);bg.setCornerRadius(dp(radius));return bg;
    }
    private TextView label(String text,int size,boolean primary){
        TextView t=new TextView(owner);
        t.setText(text);t.setTextColor(primary?INK:SUB);t.setTextSize(size);
        t.setTypeface(fonts.mono);
        t.setGravity(Gravity.CENTER_VERTICAL);
        return t;
    }
    private TextView button(String text,Runnable action){
        TextView t=label(text,15,true);
        t.setBackground(surface(PANEL,24));
        t.setGravity(Gravity.CENTER);t.setMinHeight(dp(48));t.setPadding(dp(13),0,dp(13),0);
        t.setFocusable(true);
        t.setOnClickListener(v->action.run());
        return t;
    }
    private LinearLayout.LayoutParams equal(){return new LinearLayout.LayoutParams(0,WRAP,1);}
    private void gap(LinearLayout parent,int n){
        parent.addView(new Space(owner),dp(n),dp(n));
    }

    private final class Sheet {
        final Dialog window=new Dialog(owner,android.R.style.Theme_Material_NoActionBar);
        final ExecutorService worker=Executors.newSingleThreadExecutor();
        final LruCache<ComponentName,Drawable.ConstantState> icons=new LruCache<>(44);
        final LinearLayout body=stack(false),picks=stack(true);
        final LinearLayout subtitle=stack(true);
        final TextView transport=label("Checking Portal network…",13,false);
        final TextView manage=button("VPN settings",this::manageVpn);
        final ConnectivityManager network=owner.getSystemService(ConnectivityManager.class);
        boolean watching;
        final ConnectivityManager.NetworkCallback changes=new ConnectivityManager.NetworkCallback(){
            private void changed(){body.post(()->{if(current==Sheet.this)refreshVpn();});}
            @Override public void onCapabilitiesChanged(Network n,NetworkCapabilities c){changed();}
            @Override public void onLost(Network n){changed();}
            @Override public void onAvailable(Network n){changed();}
        };
        void refreshVpn(){
            int state=Vpn.read(owner);
            transport.setText("Portal · "+Vpn.title(state));
            manage.setText(Vpn.client(owner)==null?"VPN settings":"WireGuard ↗");
        }
        void manageVpn(){
            if(!active())return;
            Intent open=Vpn.client(owner);
            if(open==null)open=Vpn.settings(owner);
            try{
                if(open!=null){owner.startActivity(open);close();return;}
            }catch(RuntimeException unavailable){}
            Toast.makeText(owner,"Open VPN settings in Android.",Toast.LENGTH_SHORT).show();
        }
        final TextView all=button("All apps",()->select(false)),games=button("Games",()->select(true));
        final EditText search=new EditText(owner);
        final TextView status=label("Reading phone apps…",13,false);
        final GridView grid=new GridView(owner);
        final Tiles tiles=new Tiles();
        final Entry[] favorites=new Entry[3];
        volatile List<Entry> entries=Collections.emptyList();
        volatile boolean ready;
        boolean filter,shortWindow;
        int selected;
        Sheet(int selected,boolean filter){this.selected=selected;this.filter=filter;}
        void open(){
            window.setOwnerActivity(owner);
            window.setTitle("Phone apps");
            window.setOnDismissListener(d->release());
            Window w=window.getWindow();
            w.setBackgroundDrawable(new ColorDrawable(Color.BLACK));
            w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE|
                WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
            body.setFilterTouchesWhenObscured(true);
            body.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
            body.setImportantForContentCapture(View.IMPORTANT_FOR_CONTENT_CAPTURE_NO_EXCLUDE_DESCENDANTS);
            body.setFocusableInTouchMode(true);
            body.setPadding(dp(16),dp(10),dp(16),0);
            if(Build.VERSION.SDK_INT>=30){
                w.setDecorFitsSystemWindows(false);
                body.setOnApplyWindowInsetsListener((view,insets)->{
                    Insets pad=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|
                        WindowInsets.Type.ime());
                    view.setPadding(pad.left+dp(16),pad.top+dp(10),pad.right+dp(16),pad.bottom);
                    return insets;
                });
            }
            body.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{
                boolean compact=b-t-v.getPaddingTop()-v.getPaddingBottom()<dp(480);
                if(compact!=shortWindow){shortWindow=compact;expand();}
            });
            LinearLayout header=stack(true);
            TextView title=label("Phone apps",26,true);
            title.setAccessibilityHeading(true);
            header.addView(title,equal());
            TextView back=button("‹  Linux",this::close);
            back.setContentDescription("Back to Linux");
            header.addView(back,WRAP,WRAP);
            body.addView(header,FILL,WRAP);
            subtitle.setPadding(0,dp(8),0,dp(12));
            transport.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            manage.setFilterTouchesWhenObscured(true);
            subtitle.addView(transport,equal());gap(subtitle,6);
            subtitle.addView(manage,WRAP,WRAP);
            refreshVpn();
            body.addView(subtitle,FILL,WRAP);
            picks.setPadding(0,0,0,dp(14));
            body.addView(picks,FILL,WRAP);
            makeSearch();
            LinearLayout tabs=stack(true);
            tabs.setPadding(0,dp(10),0,0);
            tabs.addView(all,equal());gap(tabs,8);tabs.addView(games,equal());
            body.addView(tabs,FILL,WRAP);
            status.setPadding(dp(3),dp(12),0,dp(8));
            status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            body.addView(status,FILL,WRAP);
            grid.setColumnWidth(dp(80));grid.setNumColumns(GridView.AUTO_FIT);
            grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);
            grid.setVerticalSpacing(dp(5));grid.setGravity(Gravity.CENTER);
            grid.setAdapter(tiles);
            grid.setOnItemClickListener((parent,v,index,id)->launch(tiles.getItem(index),-1));
            grid.setOnItemLongClickListener((parent,v,index,id)->edit(v,tiles.getItem(index)));
            body.addView(grid,new LinearLayout.LayoutParams(FILL,0,1));
            refresh();
            window.setContentView(body);
            w.setLayout(FILL,FILL);
            body.requestFocus();
            window.show();
            if(network!=null)try{
                network.registerDefaultNetworkCallback(changes);
                watching=true;
            }catch(RuntimeException ignored){}
            worker.execute(this::load);
        }
        void release(){
            if(current==this)current=null;
            if(watching){
                watching=false;
                try{network.unregisterNetworkCallback(changes);}catch(RuntimeException ignored){}
            }
            worker.shutdownNow();
        }
        void close(){
            if(current!=this)return;
            release();window.dismiss();
        }
        void load(){
            try{
                List<Entry> list=readApps(owner);
                Entry[] pinned=new Entry[3];
                for(Entry e:list){
                    String pkg=e.component.getPackageName();
                    int i=Arrays.asList(PACKAGES).indexOf(pkg);
                    if(i>=0&&trusted(pkg))pinned[i]=e;
                }
                owner.runOnUiThread(()->{
                    if(current!=this)return;
                    System.arraycopy(pinned,0,favorites,0,pinned.length);
                    entries=list;ready=true;
                    refresh();
                });
            }catch(RuntimeException error){
                owner.runOnUiThread(()->{
                    if(current==this)status.setText("Couldn’t load phone apps. Close and reopen Phone apps.");
                });
            }
        }
        void makeSearch(){
            LinearLayout row=stack(true);
            row.setBackground(surface(PANEL,18));
            search.setBackground(null);
            search.setPadding(dp(16),0,dp(8),0);
            search.setSingleLine(true);search.setMinHeight(dp(52));search.setTextSize(16);
            search.setHint("Search apps and games");
            search.setHintTextColor(SUB);search.setTextColor(INK);
            search.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS|
                InputType.TYPE_TEXT_VARIATION_FILTER);
            search.setTypeface(fonts.mono);
            search.setImeOptions(EditorInfo.IME_ACTION_DONE|EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING|
                EditorInfo.IME_FLAG_NO_EXTRACT_UI);
            search.setFilters(new InputFilter[]{new InputFilter.LengthFilter(96)});
            search.setOnEditorActionListener((v,action,event)->{
                if(action!=EditorInfo.IME_ACTION_DONE)return false;
                hideInput();return true;
            });
            row.addView(search,equal());
            TextView clear=button("×",()->search.setText(""));
            clear.setContentDescription("Clear search");clear.setTextSize(23);
            clear.setVisibility(View.GONE);
            row.addView(clear,dp(48),dp(48));
            search.addTextChangedListener(new TextWatcher(){
                public void beforeTextChanged(CharSequence s,int at,int n,int next){}
                public void onTextChanged(CharSequence s,int at,int prev,int n){}
                public void afterTextChanged(Editable s){
                    clear.setVisibility(s.length()==0?View.GONE:View.VISIBLE);
                    refresh();
                }
            });
            body.addView(row,FILL,WRAP);
        }
        void hideInput(){
            InputMethodManager imm=owner.getSystemService(InputMethodManager.class);
            if(imm!=null)imm.hideSoftInputFromWindow(search.getWindowToken(),0);
            body.requestFocus();
        }
        void select(boolean gamesOnly){
            selected=-1;filter=gamesOnly;
            hideInput();
            picks.removeAllViews();
            refresh();
        }
        void tab(TextView t,boolean on){
            t.setBackground(surface(on?INK:PANEL,24));
            t.setTextColor(on?Color.BLACK:INK);
            t.setSelected(on);
        }
        void expand(){
            subtitle.setVisibility(shortWindow?View.GONE:View.VISIBLE);
            picks.setVisibility((!shortWindow||selected>=0)&&!filter&&search.length()==0?View.VISIBLE:View.GONE);
        }
        void refresh(){
            tab(all,!filter);tab(games,filter);
            expand();
            if(!ready)return;
            if(picks.getChildCount()==0)makePicks();
            String query=search.getText().toString().trim().toLowerCase(Locale.ROOT);
            tiles.items.clear();
            for(Entry item:entries){
                if((!filter||item.game)&&item.key.contains(query))tiles.items.add(item);
            }
            tiles.notifyDataSetChanged();
            grid.setSelection(0);
            int n=tiles.getCount();
            String noun=filter?"game":"shortcut";
            if(n!=0)status.setText(n+" "+noun+(n==1?"":"s")+"  ·  Hold to edit Games");
            else if(filter)status.setText("No games found. Hold an icon in All apps to add a game.");
            else status.setText(query.isEmpty()?"No phone apps found.":"No matching apps.");
        }
        void makePicks(){
            for(int i=0;i<MODES.length;i++){
                if(selected>=0&&selected!=i)continue;
                int index=i;
                Entry e=favorites[i];
                boolean single=selected>=0;
                LinearLayout card=stack(single);
                int pad=dp(single?16:12);
                card.setPadding(dp(4),pad,dp(4),pad);
                card.setBackground(surface(single&&e!=null?INK:PANEL,19));
                if(e!=null){
                    ImageView icon=new ImageView(owner);
                    card.addView(icon,dp(42),dp(42));
                    loadIcon(icon,e);gap(card,single?12:6);
                    card.setContentDescription("Open "+TITLES[i]+" in Android");
                    card.setFocusable(true);
                    card.setOnClickListener(v->launch(e,index));
                }else{
                    card.setContentDescription(TITLES[i]+" unavailable");
                }
                LinearLayout caption=stack(false);
                TextView name=label(TITLES[i],single?18:13,true);
                name.setGravity(Gravity.CENTER);
                if(single&&e!=null)name.setTextColor(Color.BLACK);
                caption.addView(name);
                if(e==null)caption.addView(label("Unavailable",12,false));
                else if(single){
                    TextView hint=label("Open in Android  ↗",13,false);
                    hint.setTextColor(0xff45454d);caption.addView(hint);
                }
                card.addView(caption,WRAP,WRAP);
                if(picks.getChildCount()>0)gap(picks,8);
                picks.addView(card,equal());
            }
        }
        boolean active(){
            return current==this&&window.isShowing()&&window.getWindow().getDecorView().hasWindowFocus()
                &&!owner.isFinishing()&&!owner.isDestroyed();
        }
        void launch(Entry item,int pin){
            if(!active())return;
            try{
                String pkg=item.component.getPackageName();
                if((pin>=0||Arrays.asList(PACKAGES).contains(pkg))&&!trusted(pkg)){
                    Toast.makeText(owner,"This app’s signature does not match nu_ Portal.",Toast.LENGTH_SHORT).show();
                    return;
                }
                Intent i=pin==0?new Intent(Intent.ACTION_ASSIST).setComponent(item.component):
                    Intent.makeMainActivity(item.component).addFlags(Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
                owner.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                close();
            }catch(RuntimeException missing){
                Toast.makeText(owner,"Android couldn’t open this app. Reopen Phone apps to refresh.",Toast.LENGTH_SHORT).show();
            }
        }
        boolean edit(View anchor,Entry item){
            PopupMenu menu=new PopupMenu(owner,anchor);
            menu.getMenu().add(fonts.menuLabel(item.component.getPackageName())).setEnabled(false);
            menu.getMenu().add(fonts.menuLabel(item.game?"Remove from Games":"Add to Games")).setOnMenuItemClickListener(choice->{
                if(current!=this)return false;
                item.game=!item.game;
                String key=item.component.flattenToString();
                SharedPreferences.Editor updates=choices.edit();
                if(item.game==item.byDefault)updates.remove(key);else updates.putBoolean(key,item.game);
                updates.apply();
                refresh();
                return true;
            });
            menu.show();
            return true;
        }
        void loadIcon(ImageView icon,Entry item){
            icon.setTag(item);
            Drawable.ConstantState cached=icons.get(item.component);
            if(cached!=null){icon.setImageDrawable(cached.newDrawable(owner.getResources()));return;}
            icon.setImageDrawable(pm.getDefaultActivityIcon());
            if(current!=this)return;
            worker.execute(()->{
                try{
                    Drawable image=item.info.loadIcon(pm);
                    if(image==null)return;
                    owner.runOnUiThread(()->{
                        if(current!=this)return;
                        if(image.getConstantState()!=null)icons.put(item.component,image.getConstantState());
                        if(icon.getTag()==item)icon.setImageDrawable(image);
                    });
                }catch(RuntimeException ignored){}
            });
        }
        final class Tiles extends BaseAdapter {
            final ArrayList<Entry> items=new ArrayList<>();
            public int getCount(){return items.size();}
            public Entry getItem(int position){return items.get(position);}
            public long getItemId(int position){return position;}
            public View getView(int position,View reused,ViewGroup parent){
                Entry entry=getItem(position);
                LinearLayout tile=(LinearLayout)reused;
                if(tile==null){
                    tile=stack(false);tile.setPadding(dp(2),dp(7),dp(2),dp(5));
                    ImageView image=new ImageView(owner);
                    tile.addView(image,dp(48),dp(48));
                    gap(tile,6);
                    TextView name=label("",12,false);
                    name.setTextColor(INK);name.setGravity(Gravity.TOP|Gravity.CENTER_HORIZONTAL);
                    name.setLines(2);name.setEllipsize(TextUtils.TruncateAt.END);
                    tile.addView(name,FILL,WRAP);
                }
                tile.setContentDescription(entry.title);
                ((TextView)tile.getChildAt(2)).setText(entry.title);
                loadIcon((ImageView)tile.getChildAt(0),entry);
                return tile;
            }
        }
    }
}
