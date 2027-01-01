// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.util.concurrent.*;
import java.nio.charset.StandardCharsets;
import org.json.*;
import static art.nu.home.Nu.valid;

/** auku_ routine studio. Only an explicit Run button approves a reviewed plan. */
final class Routines {
    final Home h;
    final Auku owner;
    final SharedPreferences data;
    final PhoneActions apps;
    final RoutineRun run;
    volatile RoutinePlan policy;
    LocalBrain writer;
    int writing;
    String id="",name="",words="",source="",feedback="",modelDraft="";
    boolean glyph,fromModel;
    RoutinePlan.Program program;
    List<PhoneActions.Target> checked=Collections.emptyList();
    String reviewToken="";
    static final String[] EXAMPLES={
        "Play Oidar then start a 20 minute timer then open nu_ Guard",
        "Open news then play Oidar then navigate to ?",
        "Share text ?",
        "Show time then save a note Check the mix then open Shamwui"
    };
    static final String[] TITLES={"Focus time","Morning","On my way","Studio session"};
    static final class Saved {
        final String id,title,text;
        Saved(String k,String n,String s){id=k;title=n;text=s;}
    }
    Routines(Auku a){
        owner=a;h=a.h;data=h.getSharedPreferences("auku-routines-v1",Context.MODE_PRIVATE);
        apps=new PhoneActions(h);run=new RoutineRun(this);
    }
    synchronized RoutinePlan engine(){
        try{
            if(policy==null)policy=new RoutinePlan(new Nu(h.getAssets().open("tokens.txt")),owner.packageProgram("Routines"));
            return policy;
        }catch(Exception e){throw new IllegalStateException("Install the complete nu_ Home app.");}
    }
    void warm(){try{engine();}catch(RuntimeException ignored){}}
    void stopWriting(){writing++;if(writer!=null){writer.cancel();writer=null;}}
    void clear(){
        stopWriting();run.cancel(false);reset();
    }
    void reset(){
        id=name=words=source=feedback=modelDraft=reviewToken="";program=null;
        glyph=fromModel=false;checked=Collections.emptyList();
    }
    List<Saved> saved(){
        List<Saved> list=new ArrayList<>();
        try{
            JSONArray all=new JSONArray(data.getString("saved","[]"));
            for(int i=0;i<all.length()&&i<32;i++){
                JSONObject row=all.getJSONObject(i);
                String k=row.getString("id"),n=row.getString("title"),s=row.getString("source");
                if(k.matches("[a-f0-9-]{36}")&&n.length()<=48&&s.length()<=RoutinePlan.MAX)list.add(new Saved(k,n,s));
            }
        }catch(Exception ignored){}
        return list;
    }
    Set<String> names(){
        Set<String> found=new HashSet<>();for(String title:TITLES)found.add(Command.appKey(title));for(Saved row:saved())found.add(Command.appKey(row.title));return found;
    }
    void persist(List<Saved> entries){
        try{
            JSONArray all=new JSONArray();
            for(Saved x:entries)all.put(new JSONObject().put("id",x.id).put("title",x.title).put("source",x.text));
            data.edit().putString("saved",all.toString()).apply();
        }catch(Exception issue){throw new IllegalStateException("Cannot save this routine.");}
    }
    boolean route(String q,boolean voice){
        try{
            RoutinePlan.Draft d=engine().route(q,names());
            if("pass".equals(d.decision))return false;
            owner.profile.begin("routines",voice);
            owner.profile.step("Routines.nu","Selected the phone routine editor. No app actions run from a request alone.");
            if("list".equals(d.decision)){hub();return true;}
            if("notes".equals(d.decision)){notes();return true;}
            if("saved".equals(d.decision)){
                for(Saved saved:saved())if(Command.appKey(saved.title).equals(Command.appKey(d.title))){open(saved.id);return true;}
                for(int i=0;i<TITLES.length;i++)if(Command.appKey(TITLES[i]).equals(Command.appKey(d.title))){example(i);return true;}
                hub();h.note("Choose a saved routine by its exact name.");return true;
            }
            if(run.active()){run.view();h.note("Finish or stop the current routine first.");return true;}
            reset();name=d.title;words=d.body;
            if(words.isEmpty()){compose();return true;}
            build(false);return true;
        }catch(RuntimeException e){h.note("Open Routines to check this request.");return true;}
    }
    void banner(String title,String detail){
        TextView t=h.label(title,27,h.fg,true);t.setLetterSpacing(-.026f);h.add(t);h.gap(8);h.hint(detail);h.gap(16);
    }
    void message(String text){
        if(!text.isEmpty()){
            TextView label=h.label(text,14,h.fg,false);h.pad(label,15,12);label.setBackground(h.shape(h.panel,16,h.line));
            label.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);h.add(label);h.gap(12);
        }
    }
    void resumeButton(){
        if(!run.active())return;
        h.add(h.pill("Return to routine",true,run::view));h.gap(10);
    }
    void hub(){
        h.screen("routines",()->owner.open(false));h.heading("auku_","Plus","New routine",this::create);
        banner("Phone routines","Describe what you do. auku_ writes a nu_ program for you to check and run.");
        resumeButton();
        h.add(h.pill("Build a routine",true,this::create));h.gap(8);
        if(!words.isEmpty()||!source.isEmpty())h.option("Studio","Continue editing",name.isEmpty()?"Current draft":name,program==null?this::compose:this::preview);
        List<Saved> all=saved();
        if(!all.isEmpty()){
            h.section("Saved on this phone");
            for(Saved item:all)h.option("Play",item.title,"Say “run "+item.title+"”",()->open(item.id));
        }
        h.section("Try a routine");
        String[] icons={"Shamwui","Sun","Mono","Studio"};
        for(int i=0;i<TITLES.length;i++){int j=i;h.option(icons[i],TITLES[i],i==1?"News, Oidar and directions to a place you choose":i==2?"Write a message and choose a sharing app":EXAMPLES[i],()->example(j));}
        h.section("More");
        h.option("Book","Private notes","Read and remove notes on this phone",this::notes);
        h.option("Symbols","Action reference","Available actions and nu_ syntax",()->guide(this::hub));
        h.hint("No screen reader or background clicks. Say “run Focus time” to review a routine.");
    }
    boolean ready(){
        if(!run.active())return true;run.view();h.note("Finish or stop the current run first.");return false;
    }
    void create(){if(!ready())return;reset();compose();}
    void example(int i){if(!ready())return;reset();name=TITLES[i];words=EXAMPLES[i];build(false);}
    void open(String which){
        if(!ready())return;
        for(Saved row:saved())if(row.id.equals(which)){
            reset();id=row.id;name=row.title;source=row.text;checkSource();return;
        }
        hub();h.note("That routine is no longer saved.");
    }
    void compose(){
        h.screen("routineCompose",this::hub);h.heading("Build with auku_","Symbols","Action reference",()->guide(this::compose));
        banner("What should happen?","Use “then” between actions, or start a new line. auku_ can combine up to eight steps.");
        message(feedback);
        EditText title=h.field(name,"Name, for example Focus time",false,48);h.add(title);h.gap(12);
        h.edits(title,s->name=s);
        EditText task=h.field(words,"Play Oidar then start a 20 minute timer",true,1600);
        task.setMinLines(4);task.setMaxLines(12);h.add(task);h.edits(task,s->words=s);h.gap(14);
        h.add(h.pill("Build in nu_",true,()->build(false)));h.gap(9);
        h.pair("Add a step",this::emptySteps,"Ask local AI",this::suggest);
        h.gap(13);h.hint("Build uses the offline routine language. Ask local AI can rephrase a less precise request. It only suggests steps for you to review.");
        if(!source.isEmpty()){h.gap(10);h.add(h.pill("Open current nu_ code",false,this::edit));}
        h.section("Try this");
        for(int i=0;i<3;i++){int idx=i;h.option("Plus",TITLES[i],i==1?"News, Oidar and directions":i==2?"Share a message in an app":EXAMPLES[i],()->{task.setText(EXAMPLES[idx]);if(name.trim().isEmpty())title.setText(TITLES[idx]);});}
    }
    void emptySteps(){
        if(words.trim().isEmpty()){program=null;source="";actionList();return;}
        try{program=engine().build(words,false);source=program.source;feedback="";actionList();}
        catch(IllegalArgumentException issue){feedback=issue.getMessage();compose();}
    }
    void suggest(){
        if(words.trim().isEmpty()){h.note("Describe your routine first.");return;}
        h.screen("routineSuggest",this::compose);h.heading("Local AI");
        banner("Planning on this phone","The local model can suggest actions. Nothing here can start a routine.");
        TextView draft=h.result("Preparing auku_…");h.gap(14);
        h.add(h.pill("Cancel",false,this::compose));
        int turn=++writing;
        writer=new LocalBrain(h,(text,status,done)->{
            if(turn!=writing||!"routineSuggest".equals(h.page))return;
            draft.setText(text.isEmpty()?status:text);
            if(!done)return;
            writer=null;modelDraft=text.trim();
            if(modelDraft.isEmpty()||modelDraft.length()>1600||modelDraft.contains("UNSUPPORTED")){
                h.hint("Try shorter steps or choose Add a step.");return;
            }
            h.gap(16);h.add(h.pill("Review suggestion",true,()->build(true)));
            h.gap(8);h.add(h.pill("Edit suggestion",false,()->{words=modelDraft;feedback="Review the wording from the local model.";compose();}));
        });
        writer.guided(engine().prompt,"",words);
    }
    void build(boolean ai){
        if(!ready())return;
        try{
            RoutinePlan.Program next=engine().build(ai?modelDraft:words,ai);
            program=next;source=next.source;glyph=false;fromModel=ai;feedback="";
            owner.profile.step("Routines.nu","Wrote and compiled "+program.steps.size()+" steps locally. No step has run.");
            preview();
        }catch(IllegalArgumentException e){feedback=(ai?"The AI suggestion needs editing. ":"")+e.getMessage();compose();}
    }
    void checkSource(){
        try{
            program=engine().compile(source);feedback="";preview();
        }catch(IllegalArgumentException e){feedback=e.getMessage();program=null;edit();}
    }
    static String glyph(String key){
        switch(key){
            case "timer":case "alarm":case "time":return "Sun";
            case "maps":case "news":case "search":return "Globe";
            case "media":case "song":case "oidar":return "Shamwui";
            case "open":case "shortcut":return "Apps";
            case "panel":return "Settings";
            case "note":case "show":case "calendar":return "Book";
            default:return "Mono";
        }
    }
    void preview(){
        if(program==null){compose();return;}
        h.screen("routinePreview",this::hub);h.heading("Test routine","Studio","Edit nu_ code",this::edit);
        reviewToken="";checked=Collections.emptyList();
        if(!name.isEmpty())h.add(h.label(name,27,h.fg,true));
        else h.add(h.label("Review the steps",26,h.fg,true));
        h.gap(7);
        TextView status=h.label("Checking available apps…",14,h.sub,false);h.add(status);
        h.gap(16);
        if(fromModel)message("Local AI suggestion. Check every action, detail and app before you run.");
        final RoutinePlan.Program selected=program;
        final ArrayList<TextView> detail=new ArrayList<>();
        for(int i=0;i<selected.steps.size();i++){
            int index=i;
            RoutinePlan.Step row=selected.steps.get(i);
            LinearLayout outer=h.row();h.pad(outer,14,14);
            TextView num=h.mono(String.format(Locale.ROOT,"%02d",i+1),14,h.sub);
            outer.addView(num,h.lp(32,40));
            LinearLayout inner=h.col();
            TextView title=h.label(row.title(),17,h.fg,true);h.add(inner,title);h.space(inner,5);
            TextView target=h.label(row.action.detail,13,h.sub,false);detail.add(target);h.add(inner,target);h.grow(outer,inner);
            h.space(outer,6);outer.addView(h.glyph("Next",17,h.accent),h.lp(20,34));
            h.button(outer,"Edit step "+(i+1)+", "+row.title(),h.panel,17,h.line,()->step(index));
            h.add(outer);h.gap(8);
        }
        h.gap(6);
        final TextView execute=h.pill("Run routine",true,()->run.start(selected,checked,reviewToken));
        execute.setEnabled(false);execute.setAlpha(.42f);execute.setFilterTouchesWhenObscured(true);h.add(execute);
        h.gap(10);h.pair("Add step",this::actionList,id.length()==0?"Save":"Save changes",this::saveDialog);
        h.gap(13);h.hint("Testing checks the plan and available apps. Run starts clocks and playback as listed. Drafts and app shortcuts pause for a separate tap.");
        h.section("nu_ program");
        h.option("Studio","Read and edit code",selected.code.length+" bytes · "+selected.steps.size()+" steps",this::edit);
        if(!words.isEmpty())h.option("auku_","Edit request","Build again from your words",this::compose);
        if(!id.isEmpty()){
            h.option("Home","Home shortcut","Add or remove a direct link on Home.",()->h.pages.pinRoutine(id));
            h.option("Close","Delete saved routine","Your other routines stay in place",this::remove);
        }
        h.work(()->apps.test(engine().compile(selected.source)),targets->{
            if(program!=selected)return;
            int missing=0;
            for(int i=0;i<targets.size();i++){
                PhoneActions.Target t=targets.get(i);if(!t.ready)missing++;
                detail.get(i).setText((t.ready?"":"Unavailable · ")+t.detail);
                if(!t.ready)detail.get(i).setTextColor(h.fg);
            }
            checked=targets;
            if(missing==0){
                reviewToken=PhoneActions.hex(selected.source);
                status.setText(targets.size()+" steps checked · Nothing has run");
                execute.setAlpha(1f);execute.setEnabled(true);
            }else{
                status.setText(missing+" unavailable · Tap a step to change it");
                execute.setText("Check the steps above");
            }
        },failure->status.setText("Could not check the apps. Return and try again."));
    }
    void edit(){
        // A routine can be the first editor opened after launch. Load the embedded
        // glyph faces here even if Studio and the code translator have never run.
        h.studio.init();
        h.screen("routineCode",()->{if(program==null)compose();else if(!engine().compiler.notation(source,false).equals(engine().compiler.notation(program.source,false))){
            h.ask("Discard code changes?","Test the code to use your edits, or return to the last tested version.","Discard",()->{source=program.source;feedback="";preview();});
        }else{source=program.source;preview();}});h.heading("Routine code","Symbols","Action reference",()->guide(this::edit));
        h.hint("Each push and print pair adds a step. Test compiles this program and checks the receiving apps without opening them.");h.gap(12);
        message(feedback);
        EditText code=h.field(source,"nu_ source",true,RoutinePlan.MAX);
        code.setTypeface(glyph?h.studio.symbols:h.regular);code.setTextSize(glyph?19:14);
        code.setMinLines(9);code.setMaxLines(18);code.setLineSpacing(h.dp(3),1f);code.setSelection(0);
        h.add(code);h.gap(13);h.edits(code,s->source=s);
        h.pair(glyph?"Text":"Symbols",()->{glyph=!glyph;source=engine().compiler.notation(source,glyph);feedback="";edit();},"Test code",this::checkSource);
        h.gap(9);h.add(h.pill("Export a copy",false,()->h.export(glyph?"Routine.nus":"Routine.nu",source.getBytes(StandardCharsets.UTF_8))));
        h.gap(11);h.hint("Export includes your instructions and any text inside them. Use a private destination.");
        if(program!=null){h.gap(9);h.add(h.pill("Restore tested code",false,()->{feedback="";source=engine().compiler.notation(program.source,glyph);edit();}));}
    }
    void saveDialog(){
        if(program==null)return;
        EditText title=h.field(name,"Name this routine",false,48);title.selectAll();
        LinearLayout c=h.col();h.pad(c,20,10);h.add(c,title);
        TextView error=h.label("The name appears on your app page. Steps and text stay in nu_ Home on this phone.",14,h.sub,false);
        h.space(c,12);h.add(c,error);
        AlertDialog dialog=new AlertDialog.Builder(h,h.dialogStyle())
            .setTitle("Save routine").setView(c).setNegativeButton("Cancel",null).setPositiveButton("Save",null).create();
        dialog.show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            try{save(title.getText().toString());dialog.dismiss();h.note("Saved. Say “run "+name+"”.");preview();}
            catch(RuntimeException e){error.setText(e.getMessage());}
        });
    }
    void save(String value){
        String label=RoutinePlan.safeName(value);
        RoutinePlan.Program checked=engine().compile(program.source);
        List<Saved> all=saved();
        for(Saved x:all)if(!x.id.equals(id)){
            valid(!Command.appKey(x.title).equals(Command.appKey(label)),"Choose a different name. A routine already uses that one.");
        }
        for(int i=all.size()-1;i>=0;i--)if(all.get(i).id.equals(id))all.remove(i);
        valid(all.size()<32,"Remove a saved routine to make room.");
        String key=id.isEmpty()?UUID.randomUUID().toString():id;
        all.add(0,new Saved(key,label,engine().compiler.notation(checked.source,false)));
        persist(all);name=label;id=key;source=program.source;
    }
    void remove(){
        h.ask("Delete “"+name+"”?","This removes the routine and its Home shortcut. It won’t undo earlier actions.","Delete",()->{
            List<Saved> all=saved();for(int i=all.size()-1;i>=0;i--)if(all.get(i).id.equals(id))all.remove(i);
            persist(all);removePin(id);reset();hub();
        });
    }
    void removePin(String key){
        try{
            Shelves local=new Shelves(owner.packageProgram("Pages"),h.prefs.getString(Pages.KEY,""));
            String rid="routine."+key;
            local.home.remove(rid);local.moves.remove(rid);
            h.prefs.edit().putString(Pages.KEY,local.save()).apply();
        }catch(RuntimeException ignored){}
    }
    void notes(){
        h.screen("routineNotes",this::hub);h.heading("Private notes");
        h.hint("Saved by your routines on this phone. Only the 50 newest notes are kept.");
        JSONArray list=readNotes();if(list.length()==0){h.gap(18);h.hint("Try “save a note Check the mix”.");}
        for(int i=0;i<list.length();i++){
            JSONObject row=list.optJSONObject(i);if(row==null)continue;
            String value=row.optString("text"),key=row.optString("id");
            String date=java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM,java.text.DateFormat.SHORT).format(new Date(row.optLong("when")));
            h.gap(16);TextView t=h.label(value,17,h.fg,false);t.setTextIsSelectable(true);h.add(t);
            h.option("Close","Remove note",date,()->h.ask("Remove note?","This will delete the selected note from auku_.","Remove",()->{
                JSONArray all=readNotes();for(int k=all.length()-1;k>=0;k--)if(key.equals(all.optJSONObject(k).optString("id")))all.remove(k);
                data.edit().putString("notes",all.toString()).apply();notes();
            }));
        }
    }
    JSONArray readNotes(){try{return new JSONArray(data.getString("notes","[]"));}catch(Exception e){return new JSONArray();}}
    void note(String text)throws Exception{
        JSONArray all=readNotes();JSONArray list=new JSONArray();
        list.put(new JSONObject().put("id",UUID.randomUUID().toString()).put("when",System.currentTimeMillis()).put("text",text));
        for(int i=0;i<Math.min(49,all.length());i++)list.put(all.get(i));
        data.edit().putString("notes",list.toString()).apply();
    }
    void guide(Runnable back){
        h.screen("routineHelp",back);h.heading("Actions");
        h.hint("One action per line in the builder. In nu_ code, write each line as a quoted value. Timer values in code use seconds. Use 24-hour times for alarms.");
        h.gap(12);h.result("push \"oidar\"\nprint\npush \"timer 1200\"\nprint\nhalt");
        h.gap(10);h.hint("Use ? as the whole argument of maps, share, sms, email or search to ask for fresh text during a run. It is not saved with the routine.");
        for(RoutinePlan.Action a:engine().verbs){
            h.section(a.label);h.add(h.mono(a.key,14,h.fg));h.gap(4);h.hint(a.detail);
        }
    }
    void actionList(){
        if(program!=null&&program.steps.size()>=8){h.note("Eight steps already. Remove a step first.");return;}
        h.screen("routineAdd",()->{if(program==null)compose();else preview();});h.heading("Add step");
        h.hint("Pick an action your installed apps support.");h.gap(10);
        for(RoutinePlan.Action a:engine().verbs)h.option(glyph(a.key),a.label,a.detail,()->{
            if(a.key.equals("open")||a.key.equals("shortcut")){pick(a.key,-1);return;}
            if(a.key.matches("time|news")){apply(-1,engine().validate(a.key,"",1));return;}
            change(a.key,-1,"");
        });
    }
    void step(int index){
        RoutinePlan.Step item=program.steps.get(index);
        h.screen("routineStep",this::preview);h.heading("Step "+(index+1));
        banner(item.title(),item.action.detail);
        String key=item.action.key;
        if(index<checked.size()&&!checked.get(index).clockSettings.isEmpty()){
            String pkg=checked.get(index).clockSettings;
            message("Clock cannot show alerts. Review its notification settings, then return to test again.");
            h.option("Settings","Clock notifications",pkg,()->{
                if(!h.start(new Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE,pkg)))h.note("Open notification settings for Clock in Android.");
            });
            h.gap(12);h.add(h.pill("Test again",false,this::preview));h.gap(10);
        }
        if(!key.matches("news|time")){
            h.add(h.pill("Change step",true,()->{
                if(key.equals("open")||key.equals("shortcut"))pick(key,index);else change(key,index,item.arg);
            }));h.gap(9);
        }
        if(index>0)h.option("Up","Move earlier",null,()->move(index,-1));
        if(index<program.steps.size()-1)h.option("Switch","Move later",null,()->move(index,1));
        h.option("Close","Remove step",null,()->apply(index,null));
    }
    void move(int i,int shift){
        List<RoutinePlan.Step> list=new ArrayList<>(program.steps);
        Collections.swap(list,i,i+shift);replace(list);
    }
    void apply(int pos,RoutinePlan.Step step){
        List<RoutinePlan.Step> list=program==null?new ArrayList<>():new ArrayList<>(program.steps);
        if(step==null){list.remove(pos);}
        else if(pos==-1)list.add(step);
        else list.set(pos,step);
        replace(list);
    }
    void replace(List<RoutinePlan.Step> steps){
        glyph=false;words="";feedback="";
        if(steps.size()==0){program=null;source="";actionList();return;}
        source=engine().write(steps);program=engine().compile(source);preview();
    }
    void change(String key,int index,String arg){
        RoutinePlan.Action action=engine().get(key);
        Runnable back=index<0?this::actionList:this::preview;
        h.screen("routineEdit",back);h.heading(action.label);h.hint(action.detail);h.gap(14);
        if(key.equals("panel")||key.equals("media")){
            String[] options=key.equals("panel")?new String[]{"bluetooth","wifi","cast","volume"}:new String[]{"pause","resume","next","previous","stop"};
            for(String s:options)h.option(glyph(key),s.substring(0,1).toUpperCase(Locale.ROOT)+s.substring(1),null,()->apply(index,engine().validate(key,s,1)));
            return;
        }
        boolean ask=key.matches("maps|share|sms|email|search");
        String hint=key.equals("timer")?"Duration, for example 15 minutes":key.equals("alarm")?"Time, for example 07:30":key.equals("dial")?"Phone number":key.equals("maps")?"Destination":key.equals("oidar")?"Station, song or blank for Oidar":"Text";
        if(key.equals("timer")&&!arg.isEmpty())arg=RoutinePlan.duration(Integer.parseInt(arg));
        EditText field=h.field(ask&&arg.equals("?")?"":arg,hint,false,320);h.add(field);h.gap(14);
        TextView error=h.label("",14,h.sub,false);
        h.add(h.pill(index<0?"Add step":"Apply change",true,()->{
            String value=field.getText().toString().trim();
            try{
                if(key.equals("timer"))value=""+RoutinePlan.seconds(value);
                if(key.equals("alarm"))value=RoutinePlan.clock(value);
                apply(index,engine().validate(key,value,1));
            }catch(RuntimeException issue){error.setText(issue.getMessage());}
        }));
        if(ask){h.gap(8);h.add(h.pill("Ask me each time",false,()->apply(index,engine().validate(key,"?",1))));}
        h.gap(12);h.add(error);h.keyboard(field);
    }
    void pick(String key,int index){
        boolean shortcut=key.equals("shortcut");
        Runnable back=index<0?this::actionList:this::preview;
        h.screen("routineApps",back);h.heading(shortcut?"App shortcuts":"Choose an app");
        if(shortcut){h.hint("Choose an app to read the shortcuts it offers to Android Home. Saved shortcuts always ask before opening.");h.gap(12);}
        EditText filter=h.field("","Filter apps",false,96);h.add(filter);
        TextView summary=h.label("Reading app names…",14,h.sub,false);h.gap(10);h.add(summary);
        LinearLayout rows=h.col();h.add(rows);
        h.work(h.library::launchers,list->{
            Runnable render=()->{
                String term=Command.appKey(filter.getText().toString());
                rows.removeAllViews();int count=0;
                for(Library.Entry e:list){
                    if(!term.isEmpty()&&!Command.appKey(e.title).contains(term)&&!Command.appKey(e.id).contains(term))continue;
                    if(++count>40)continue;
                    LinearLayout row=h.row();h.pad(row,4,10);ImageView icon=new ImageView(h);
                    h.library.load(icon,e,h.generation);row.addView(icon,h.lp(40,40));h.space(row,12);
                    LinearLayout label=h.col();h.add(label,h.label(e.title,16,h.fg,true));h.space(label,4);h.add(label,h.label(e.id,12,h.sub,false));h.grow(row,label);
                    h.button(row,e.title,Color.TRANSPARENT,14,0,()->{
                        if(!shortcut){try{apply(index,engine().validate("open",e.id,1));}catch(RuntimeException ex){h.note("Choose a shorter app name.");}}
                        else chooseShortcut(e,index);
                    });
                    h.add(rows,row);h.rule(rows);
                }
                summary.setText(count>40?"First 40 of "+count+" · Type to narrow the list":count+" apps");
            };
            h.edits(filter,s->render.run());render.run();
        },error->summary.setText("Could not read the app list."));
    }
    void chooseShortcut(Library.Entry entry,int index){
        h.screen("routineShortcut",()->pick("shortcut",index));h.heading(entry.title);
        TextView msg=h.label("Checking for actions…",14,h.sub,false);h.add(msg);
        h.work(()->apps.shortcuts(entry.id),results->{
            msg.setText(results.isEmpty()?"This app offers no available Android shortcuts.":"Choose a shortcut. Check any action in the receiving app.");
            for(ShortcutInfo info:results)h.option("External",Library.clean(info.getShortLabel()),entry.id,()->{
                try{apply(index,engine().validate("shortcut",PhoneActions.shortcutKey(info),1));}
                catch(IllegalArgumentException issue){h.note("That shortcut is unavailable.");}
            });
        },reason->msg.setText("To use app shortcuts, select nu_ Home as your Android Home. Some apps don’t offer shortcuts."));
    }
}
