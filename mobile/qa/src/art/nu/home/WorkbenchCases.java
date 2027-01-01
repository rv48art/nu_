// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;

final class WorkbenchCases {
    final Smoke t;
    final Home h;
    final Pages p;
    final Coder c;
    final boolean film;
    long start;
    WorkbenchCases(Smoke s){t=s;h=s.h;p=h.pages;c=h.auku.coder;film=s.suite.equals("worktour");}
    void shot(String label)throws Exception{
        if(t.privateUi)return;
        if(film){
            t.waitForIdleSync();
            t.say("Cue "+(SystemClock.elapsedRealtime()-start)+" "+label);
            SystemClock.sleep(2600);
        }else t.snap(label);
    }
    void settle(){t.waitForIdleSync();SystemClock.sleep(360);}
    void swipe(boolean left){
        int[] box=new int[4];
        t.ui(()->{
            p.frame.getLocationOnScreen(box);box[2]=p.frame.getWidth();box[3]=p.frame.getHeight();
        });
        long down=SystemClock.uptimeMillis();
        for(int i=0;i<=17;i++){
            int action=i==0?0:i==17?1:2;
            float dx=.16f+.68f*i/17f;
            float x=box[0]+(left?1-dx:dx)*box[2];
            float y=box[1]+box[3]*.43f;
            MotionEvent event=MotionEvent.obtain(down,SystemClock.uptimeMillis(),action,x,y,0);
            event.setSource(InputDevice.SOURCE_TOUCHSCREEN);
            try{t.sendPointerSync(event);}finally{event.recycle();}
            SystemClock.sleep(film?20:9);
        }
        settle();
    }
    void onHome(){
        t.until(()->p.frame!=null&&p.frame.getWidth()>0&&p.layout!=null&&!p.refreshing&&p.total()>1,20,"Rendered Home and page rules");
        t.require(t.is(()->t.find(h.root,"Ask auku_")!=null),"Ask auku_ stays in the dock");
    }
    void basic(){
        if(t.privateUi){
            // A detached view has no window traversal to run View.post in onSizeChanged.
            // Prepare the same layout once both the app list and frame are ready.
            t.until(()->p.frame!=null&&p.layout!=null&&!p.refreshing,20,"Launcher inventory ready");
            t.ui(()->{t.display.layout(h.root);p.resize();t.display.layout(h.root);});
        }
        onHome();
        t.ui(()->{
            HashSet<String> found=new HashSet<>();
            for(Shelves.Page page:p.layout.pages)for(String id:page.icons){
                if(p.layout.folder(id))for(String k:p.layout.contents.get(id))t.require(found.add(k),"Repeated item");
                else t.require(found.add(id),"Repeated shortcut");
            }
            t.require(found.equals(p.icons.keySet()),"Missing launcher shortcut");
            t.require(p.layout.columns>=2&&p.layout.rows>=1,"Page geometry");
            t.require(p.icons.containsKey("Code"),"Code shortcut");
        });
        t.say("PASS  All eligible launchers represented once, built-in auku_ tools included.");
    }
    void choosePin(String title) throws Exception {
        t.ui(()->((EditText)t.find(h.root,"Filter apps")).setText(title));
        settle();
        t.ui(()->{
            View v=t.find(h.root,title+", available");
            t.require(v!=null&&v.getParent() instanceof ListView,"Available shortcut "+title);
            ListView list=(ListView)v.getParent();
            t.require(list.performItemClick(v,list.getPositionForView(v),0),"Select "+title);
        });
    }
    boolean colourIcon(String title){
        View v=t.find(p.homeArea,title);
        if(!(v instanceof LinearLayout))return false;
        View art=((LinearLayout)v).getChildAt(0);
        if(!(art instanceof ImageView))return false;
        ImageView icon=(ImageView)art;
        if(icon.getColorFilter()!=null||icon.getDrawable()==null||icon.getWidth()==0)return false;
        android.graphics.Bitmap b=android.graphics.Bitmap.createBitmap(40,40,android.graphics.Bitmap.Config.ARGB_8888);
        try{
            android.graphics.Canvas board=new android.graphics.Canvas(b);
            board.scale(40f/icon.getWidth(),40f/icon.getHeight());icon.draw(board);
            for(int y=0;y<40;y++)for(int x=0;x<40;x++){
                int c=b.getPixel(x,y),r=(c>>16)&255,g=(c>>8)&255,k=c&255;
                if((c>>>24)>160&&Math.max(r,Math.max(g,k))-Math.min(r,Math.min(g,k))>40)return true;
            }
        }finally{b.recycle();}
        return false;
    }
    void menuTap(String target){
        t.ui(()->{
            t.require(h.options.dialog!=null&&h.options.dialog.isShowing(),"Options open");
            View root=h.options.dialog.getWindow().getDecorView();
            for(String label:new String[]{"Delete","Home screen","Information"})
                t.require(t.find(root,label)!=null,"Action "+label);
            View v=t.find(root,target);
            t.require(v!=null,"Menu item "+target);
            while(!v.isClickable()&&v.getParent() instanceof View)v=(View)v.getParent();
            t.require(v.isEnabled()&&v.performClick(),"Select "+target);
        });
        t.waitForIdleSync();
    }
    void options()throws Exception{
        t.require(!t.privateUi,"QA emulator");
        onHome();settle();
        t.ui(()->{
            for(int i=0;i<16;i++){
                boolean allowed=(i&8)!=0,system=(i&4)!=0,pinned=(i&2)!=0,room=(i&1)!=0;
                List<Object> menu=h.options.rows(allowed,system,pinned,room);
                t.require(menu.size()==12&&menu.get(1).equals("Delete")&&menu.get(5).equals("Home screen")&&
                    menu.get(9).equals("Information"),"Three rows "+i);
                t.require(menu.get(3).equals(allowed&&!system?"confirm":"locked"),"Permission "+i);
                t.require(menu.get(7).equals(pinned?"unpin":room?"pin":"arrange"),"Shortcut "+i);
                t.require(menu.get(11).equals("info"),"Details "+i);
            }
            Library.Entry found=null;
            for(Pages.Item item:p.icons.values())if(item.entry!=null&&item.entry.id.equals(Home.GUARD))found=item.entry;
            t.require(found!=null,"Guard is registered");
            View target=p.cell(found.component.flattenToString());
            t.require(target.performLongClick(),"Hold app page icon");
            View controls=h.options.dialog.getWindow().getDecorView();
            View disabled=t.find(controls,"Delete. Preinstalled app");
            t.require(disabled!=null&&!disabled.isEnabled()&&!disabled.isClickable(),"Protected system package");
            h.options.close();
            Intent info=h.options.systemIntent(Home.GUARD,false);
            t.require(info!=null&&info.getComponent()!=null&&"package:art.nu.guard".equals(info.getDataString()),"Android app settings");
            Intent request=h.options.systemIntent(Home.GUARD,true);
            t.require(request!=null&&request.getComponent()!=null&&Intent.ACTION_DELETE.equals(request.getAction()),"System confirmation handler");
        });
        t.say("PASS  Android app actions and protected package handling");
    }
    void pins()throws Exception{
        t.require(t.is(()->p.index==0&&p.layout.home.isEmpty()&&p.homeArea.getChildCount()==0),
            "First screen starts empty");
        t.tap("All apps");t.checkPage("apps");
        t.until(()->h.library.visibleGrid.getChildCount()>=4,10,"App drawer visible");
        settle();shot("OriginalIcons");
        t.ui(()->{
            GridView apps=h.library.visibleGrid;
            View first=apps.getChildAt(0);
            t.require(t.find(first,"Calendar")!=null,"First launcher");
            t.require(apps.getOnItemLongClickListener().onItemLongClick(apps,first,0,0),"Hold app in drawer");
        });
        t.checkPage("apps");settle();
        menuTap("Add shortcut");onHome();settle();
        t.require(t.is(()->p.layout.home.size()==1&&t.find(p.homeArea,"Calendar")!=null),"Pin via drawer");
        t.ui(()->t.require(p.homeArea.performLongClick(),"Hold background"));
        t.checkPage("homePins");t.tap("Add shortcuts");t.checkPage("addApps");settle();
        choosePin("Gallery");choosePin("Files");choosePin("Clock");
        t.ui(()->((EditText)t.find(h.root,"Filter apps")).setText(""));
        settle();shot("PickShortcuts");
        t.tap("Add 3 apps");onHome();settle();
        t.until(()->p.layout.home.size()==4&&(colourIcon("Gallery")||colourIcon("Calendar")||colourIcon("Files")),12,"Original colour pixels");
        shot("HomePinned");
        t.ui(()->t.require(t.find(p.homeArea,"Calendar").performLongClick(),"Hold pinned launcher"));
        menuTap("Organise shortcut");
        t.checkPage("homeShortcut");shot("ArrangeShortcut");
        t.tap("Move later");t.checkPage("homePins");shot("HomeEditor");
        t.tap("Done");onHome();settle();
        t.require(t.is(()->p.homeLabel(p.layout.home.get(1)).equals("Calendar")),"Reordered and saved");
        t.ui(()->t.require(t.find(p.homeArea,"Calendar").performLongClick(),"Hold after saving"));
        menuTap("Remove shortcut");onHome();settle();
        t.require(t.is(()->p.layout.home.size()==3&&t.find(p.homeArea,"Calendar")==null&&
            p.icons.values().stream().anyMatch(a->a.label.equals("Calendar"))),"Only Home copy removed");
        t.say("PASS  Blank Home, drawer shortcut, multiple pins, colour pixels, reorder and remove.");
    }
    void pages()throws Exception{
        if(t.privateUi)throw new AssertionError("Page editing is emulator-only");
        String before=h.prefs.getString(Pages.KEY,null);
        try{
            basic();shot("PagesHome");pins();swipe(true);
            t.require(t.is(()->p.index==1),"Left swipe");shot("PagesNu");
            swipe(true);t.require(t.is(()->p.index==2),"Next swipe");shot("PagesDaily");
            swipe(false);t.require(t.is(()->p.index==1),"Right swipe");
            t.tap("App pages");t.checkPage("pages");shot("PagesOverview");
            t.tap("Open nu_");onHome();settle();
            t.ui(()->{
                View target=t.find(h.root,"Music");
                t.require(target!=null&&target.performLongClick(),"Hold app");
            });
            t.checkPage("move");shot("MoveApp");
            t.ui(()->p.create("nu","Music"));t.checkPage("pageName");settle();
            t.ui(()->{
                EditText value=(EditText)t.find(h.root,"Folder name");
                value.setText("Listen");
            });t.tap("Move");t.checkPage("folder");
            t.tap("Add apps");t.checkPage("addApps");settle();
            t.ui(()->{
                EditText search=(EditText)t.find(h.root,"Filter apps");
                search.setText("Devices");
            });settle();
            t.ui(()->{
                View v=t.find(h.root,"Devices, available");
                t.require(v!=null&&v.getParent() instanceof ListView,"Folder selection");
                ListView list=(ListView)v.getParent();
                t.require(list.performItemClick(v,0,0),"Multi-select");
            });
            t.tap("Move 1 app");t.checkPage("folder");shot("ListenFolder");
            t.tap("Back");onHome();settle();
            t.require(t.is(()->t.find(h.root,"Listen folder")!=null),"Saved folder");
            shot("PagesFolder");t.tap("Listen folder");t.checkPage("folder");
            t.tap("Edit folder");t.checkPage("pageEdit");
            t.tap("Add to Home");onHome();settle();
            t.require(t.is(()->t.find(p.homeArea,"Listen folder")!=null),"Folder pinned");shot("HomeFolder");
            t.tap("Listen folder");t.checkPage("folder");t.tap("Edit folder");t.checkPage("pageEdit");
            t.ui(()->p.name(p.layout.where("Music"),null,null));t.checkPage("pageName");settle();
            t.ui(()->((EditText)t.find(h.root,"Folder name")).setText("Sound"));
            t.tap("Save");t.checkPage("folder");t.tap("Back");onHome();
            t.until(()->t.find(h.root,"Sound folder")!=null,10,"Renamed folder retained");
            t.tap("Edit page");t.checkPage("pageEdit");
            t.ui(()->p.create(null,"Symbols"));settle();
            t.ui(()->((EditText)t.find(h.root,"Page name")).setText("Studio tools"));
            t.tap("Move");onHome();settle();
            t.until(()->p.description().startsWith("Studio tools")&&t.find(h.root,"Symbols")!=null,10,"Custom page");
            shot("CustomPage");
            t.ui(h::back);onHome();t.require(t.is(()->p.index==0),"Back goes to primary Home");
            t.tap("All apps");t.checkPage("apps");t.tap("Browse app pages");onHome();settle();
            t.require(t.is(()->p.index==1),"List to pages");t.ui(h::back);
            t.say("PASS  Actual horizontal gestures, folder, multi-select, rename, custom page and drawer.");
        }finally{
            t.ui(()->{
                SharedPreferences.Editor e=h.prefs.edit();
                if(before==null)e.remove(Pages.KEY);else e.putString(Pages.KEY,before);
                e.apply();p.layout=null;h.home();
            });
        }
    }
    void noForeign(){
        t.require(t.is(()->c.brain==null&&h.auku.voice.turn==null&&h.auku.active==null),"No cloud, model or microphone for direct conversion");
    }
    void code()throws Exception{
        t.until(()->h.auku.grammar.isDone(),25,"grammar");
        t.ui(()->h.auku.open(false));t.checkPage("auku");shot("CodeTools");
        t.tap("Code");t.checkPage("code");shot("Coding");
        t.ui(()->c.input.setText("Print the first 8 Fibonacci numbers"));
        t.tap("Write code");
        t.until(()->c.result!=null,12,"Fibonacci draft");noForeign();settle();shot("Fibonacci");
        t.require(t.is(()->c.lastRun.isEmpty()&&c.result.source.contains("jump again")),"Draft only");
        t.tap("Run nu_");t.until(()->c.lastRun.equals("0\n1\n1\n2\n3\n5\n8\n13"),12,"Fibonacci run");
        t.ui(()->h.auku.open(false));t.ui(()->h.auku.submit("Translate Python to nu_"));t.checkPage("code");
        t.require(t.is(()->c.from==Translator.PY&&c.to==Translator.NU&&c.mode.equals("convert")),"Python request");
        t.tap("Load sample");shot("PythonInput");t.tap("Convert code");
        t.until(()->c.result!=null,12,"Python to nu_");settle();shot("PythonToNu");
        noForeign();t.tap("Run nu_");t.until(()->c.lastRun.equals("55"),10,"Converted loop");
        t.ui(()->h.scroll.fullScroll(View.FOCUS_DOWN));settle();shot("CodeSize");
        t.tap("Swap languages");t.checkPage("code");t.tap("Convert code");
        t.until(()->c.result!=null&&c.result.text.contains("while")&&c.result.text.contains("print"),12,"nu_ to Python");settle();shot("NuToPython");
        t.ui(()->{c.to=Translator.JS;c.clear();c.show();});t.tap("Convert code");
        t.until(()->c.result!=null&&c.result.text.contains("console.log"),12,"nu_ to JS");settle();shot("NuToJavaScript");
        t.ui(()->{c.to=Translator.SYMBOLS;c.clear();c.show();});t.tap("Convert code");
        t.until(()->c.result!=null&&c.result.text.contains("\ue001"),12,"Symbols");settle();shot("NuToSymbols");
        t.tap("Run nu_");t.until(()->c.lastRun.equals("55"),10,"Glyph loop");
        t.ui(()->h.auku.open(false));t.ui(()->h.auku.heard("write code for factorial of 5",false,false));
        t.until(()->h.page.equals("code")&&c.result!=null&&c.title.equals("Factorial"),16,"Voice to code");
        t.tap("Run nu_");t.until(()->c.lastRun.equals("120"),12,"Factorial result");
        t.ui(()->{c.from=Translator.JS;c.to=Translator.NU;c.drafts[3]="console.log(42);";c.clear();c.mode="convert";c.show();});
        t.tap("Convert code");t.until(()->c.result!=null,10,"JS to nu_");t.tap("Run nu_");t.until(()->c.lastRun.equals("42"),10,"JS converted");
        t.ui(()->c.input.setText("let x = 1;\nfetch('https://invalid')"));t.tap("Convert code");
        t.until(()->c.lastInfo.contains("Line 2")&&c.result==null,10,"Line number for unsupported API");
        t.ui(()->h.studio.load("Squares","push 6\nsquare\nprint\nhalt\n"));t.tap("Ask auku_ about this code");t.checkPage("code");
        t.require(t.is(()->c.input.getText().toString().contains("square")),"Studio draft transfer");
        t.tap("Back");t.checkPage("editor");
        t.say("PASS  Write, run, Python, JS, symbols, refusal of unsupported input, voice and editor handoff.");
    }
    void ai()throws Exception{
        t.ui(()->{c.from=Translator.PY;c.to=Translator.NU;c.drafts[2]="price = 7\nprint(price * 3)";c.open("explain");});
        t.tap("Explain code");
        t.until(()->c.brain==null&&!c.lastInfo.isEmpty(),180,"Offline AI explanation");
        t.require(!c.explanation.isEmpty(),"Missing explanation. "+c.lastInfo);
        t.say("AI explanation  "+c.explanation.replace('\n',' ').substring(0,Math.min(c.explanation.length(),260)));
        t.require(t.is(()->c.lastRun.isEmpty()),"Explanation did not run source");shot("Explanation");
        t.ui(()->{c.open("write");c.input.setText("Print the result of 19 plus 23");c.write(true);});
        t.until(()->c.brain==null&&!c.lastInfo.isEmpty(),180,"AI draft");
        t.require(c.result!=null||!c.explanation.isEmpty(),"No draft. "+c.lastInfo);
        t.say("Draft  "+(c.result==null?"needs editing":c.result.source.replace('\n',' ').substring(0,Math.min(c.result.source.length(),250))));
        t.require(t.is(()->c.lastRun.isEmpty()),"No automatic execution");shot("ModelCode");
        if(c.result!=null){
            t.tap("Run nu_");t.until(()->!c.lastRun.isEmpty(),10,"Run generated nu_ in sandbox");
            t.say("AI sample in nu_  "+c.lastRun.substring(0,Math.min(90,c.lastRun.length())));
        }
    }
    void run()throws Exception{
        start=SystemClock.elapsedRealtime();
        if(t.suite.equals("pages")||film)pages();
        if(t.suite.equals("coding")||film)code();
        if(t.suite.equals("aicode"))ai();
        if(t.suite.equals("localcode")){basic();code();}
    }
}
