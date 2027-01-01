// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import static android.view.Gravity.*;

/** Private learning data and an observable execution trace. No text is
 * persisted by observing a question, running the model or recording a rating. */
final class Profile {
    final Auku owner;
    final Home h;
    final SharedPreferences data;
    final List<String[]> events=new ArrayList<>();
    static final String[] PROGRAMS={"auku_","Route","Spoken","Answer","Mind","Personal","Learn","Write","Translate","Digest","Phrasebook","Pages","News","Peers","Routines"};
    static final String[] DESCRIPTIONS={"Actions, shortcut names and tools","Command grammar","Speech corrections","Online answer decisions",
        "Topics and response planning","My local rules","Style model and feedback","Examples and coding requests","Code generator","Passage ranking","Common translations","App groups and layout","Local filters and dated headlines","Consent for another AI","Phone routine builder and execution checks"};
    volatile Learning current;
    volatile Nu compiler;
    Learning.Plan plan;
    String topic="General",testQuestion="How do you learn?",editing="",editSource="",verified="",editInfo="";
    boolean glyph,voted,canVote,started;
    long clock;
    String action="";
    Profile(Auku a){
        owner=a;h=a.h;data=h.getSharedPreferences("auku-learning",Context.MODE_PRIVATE);
    }
    boolean enabled(){return data.getBoolean("enabled",true);}
    String own(String key){return data.getString("code."+key,null);}
    String source(String key)throws IOException{
        String code=own(key);return code==null?owner.program(key):code;
    }
    synchronized Learning build(String key,String custom)throws IOException{
        if(compiler==null)compiler=new Nu(h.getAssets().open("tokens.txt"));
        String learn=key.equals("Learn")?custom:source("Learn");
        String personal=key.equals("Personal")?custom:source("Personal");
        return new Learning(owner.packageProgram("Mind"),owner.program("Mind"),Learning.compile(compiler,learn),Learning.compile(compiler,personal));
    }
    synchronized Learning engine()throws IOException{
        if(current==null)current=build("","");
        return current;
    }
    synchronized void warm(){try{engine();}catch(Exception ignored){}}
    void clear(){
        events.clear();plan=null;voted=canVote=started=false;action="";
    }
    void begin(String command,boolean voice){
        if(command.equals("trace")||command.equals("profile"))return;
        clear();started=true;clock=SystemClock.elapsedRealtime();action=command;
        if(voice)step("Voice input","Speech recognised in the foreground. The review check passed.");
        step("Route.nu","Read the "+(voice?"spoken":"typed")+" words as a direct request.");
        step("auku_.nu","Chose the "+command.replace('-',' ')+" action.");
    }
    void step(String name,String description){
        if(!started||events.size()>=24)return;
        long ms=SystemClock.elapsedRealtime()-clock;
        events.add(new String[]{name,description,ms<1000?ms+" ms":String.format(Locale.ROOT,"%.1f s",ms/1000D)});
    }
    static String weight(String topic,int i){return "w."+topic+"."+i;}
    double[] weights(String category){
        double[] x=new double[4];
        if(enabled())for(int i=0;i<4;i++)x[i]=data.getFloat(weight(category,i),0f);
        return x;
    }
    String recalled(String q){
        String key=Learning.key(q);return key==null||!enabled()?"":data.getString("answer."+key,"");
    }
    String prepare(String q){
        canVote=false;voted=false;
        try{
            Learning learner=engine();
            String kind=learner.topic(q);
            plan=learner.plan(q,weights(kind));topic=kind;
            step("Mind.nu","Topic · "+kind);
            step("Learn.nu",enabled()?"Predicted a "+Learning.STYLE[plan.pick.index].toLowerCase(Locale.ROOT)+" reply from four local weights.":"Learning paused. Used the starting weights.");
            String learned=recalled(q);
            if(!learned.isEmpty()){
                step("My answers","Used your saved answer for this exact question.");return learned;
            }
            if(!plan.answer.isEmpty()){
                step("Personal.nu","Matched a local reply. The result is displayed as text.");return plan.answer;
            }
            step("Personal.nu","Response guidance · "+plan.guidance);
        }catch(IOException|RuntimeException ex){
            plan=null;step("Fallback","Personal code returned an invalid result. The built-in chat settings are active.");
        }
        return "";
    }
    void markModel(){
        step("Qwen3 0.6B","Started local text generation. Generated words cannot trigger actions.");
    }
    void finish(boolean ok){
        canVote=ok&&plan!=null;
        step("Output",ok?"Displayed the local answer.":"The local model did not return text.");
    }
    void rate(int style,boolean positive){
        if(plan==null||voted||!canVote||!enabled())return;
        String subject=plan.pick.topic;
        try{
            double[] previous=weights(subject);
            double[] next=engine().train(previous,style,positive);
            Learning.Prediction p=engine().predict(subject,next);
            SharedPreferences.Editor edit=data.edit().putString("undo.subject",subject).putInt("undo.count",data.getInt("count."+subject,0));
            for(int i=0;i<4;i++)edit.putFloat("undo."+i,(float)previous[i]).putFloat(weight(subject,i),(float)next[i]);
            edit.putInt("count."+subject,data.getInt("count."+subject,0)+1).apply();
            voted=true;topic=subject;
            step("Learn.nu","Updated four weights. Next preference for "+subject+" · "+Learning.STYLE[p.index]);
            h.note("Saved feedback for "+subject);owner.readOption();
        }catch(IOException|RuntimeException ex){h.note("Feedback was not saved. Check Learn.nu.");}
    }
    void undo(){
        String subject=data.getString("undo.subject","");
        if(subject.isEmpty())return;
        SharedPreferences.Editor edit=data.edit().putInt("count."+subject,data.getInt("undo.count",0));
        for(int i=0;i<4;i++)edit.putFloat(weight(subject,i),data.getFloat("undo."+i,0)).remove("undo."+i);
        edit.remove("undo.subject").remove("undo.count").apply();topic=subject;voted=false;
        step("Undo","Restored the previous weights for "+subject+".");
    }
    void rateMenu(){
        if(plan==null)return;
        final Learning.Plan p=plan;
        String[] choices={"Less like this","Balanced","Shorter","Step by step","More examples","Teach an exact answer"};
        new AlertDialog.Builder(h,h.dialogStyle())
            .setTitle("Improve future replies").setItems(choices,(d,i)->{
                if(p!=plan)return;
                if(i==5)teach(owner.question,owner.reply,()->owner.open(false));
                else rate(i==0?p.pick.index:i-1,i!=0);
            }).show();
    }
    void footer(LinearLayout l){
        if(canVote&&enabled()&&!voted&&plan!=null){
            h.space(l,12);
            LinearLayout row=h.row();h.grow(row,h.pill("Helpful",false,()->rate(plan.pick.index,true)));
            h.space(row,8);h.grow(row,h.pill("Improve",false,this::rateMenu));h.add(l,row);
        }
        if(voted){h.space(l,10);h.add(l,h.label("Feedback saved on this phone",13,h.sub,false));}
        h.space(l,5);
        h.add(l,h.tile("Learn","How auku_ answered",!events.isEmpty()?events.size()+" steps  ·  View process and code":"View learning and code","Next",this::process));
    }
    void process(){
        h.screen("process",()->owner.open(false));h.heading("auku_ process","Learn","Learning and code",this::show);
        if(events.isEmpty()){
            h.hint("Ask auku_ a question to see which programs ran. This activity list is kept in memory.");
        }else{
            h.add(h.label("Last request",26,h.fg,true));h.gap(9);
            h.hint("Observed actions and elapsed time since the command was recognised. Clear the conversation to erase this list.");h.gap(11);
            int i=0;
            for(String[] data:events){
                final String name=data[0];
                LinearLayout row=h.row();
                TextView id=h.mono(String.format(Locale.ROOT,"%02d",++i),12,h.accent);
                id.setGravity(CENTER);id.setBackground(h.shape(h.panel,20,h.line));
                row.addView(id,h.lp(38,38));h.space(row,10);
                h.grow(row,h.label(name,17,h.fg,true));row.addView(h.mono(data[2],11,h.sub),h.lp(Home.AUTO,36));
                if(name.endsWith(".nu")){
                    h.space(row,6);row.addView(h.glyph("Next",17,h.accent),h.lp(20,36));
                    h.button(row,"View "+name,h.bg,12,0,()->view(name.substring(0,name.length()-3),this::process));
                }
                h.gap(12);h.add(row);h.gap(8);
                TextView detail=h.label(data[1],14,h.sub,false);h.pad(detail,48,0,0,0);h.add(detail);h.gap(12);h.rule(h.body);
            }
        }
        h.gap(16);h.add(h.pill("Learning and code",true,this::show));
        if(canVote&&Learning.key(owner.question)!=null){h.gap(9);h.add(h.pill("Teach an answer",false,()->teach(owner.question,owner.reply,this::process)));}
    }
    int total(){
        int n=0;for(String s:Learning.TOPICS)n+=data.getInt("count."+s,0);return n;
    }
    List<String> learned(){
        List<String> keys=new ArrayList<>();
        for(String key:data.getAll().keySet())if(key.startsWith("answer."))keys.add(key.substring(7));
        Collections.sort(keys);return keys;
    }
    void show(){
        h.screen("learning",()->owner.open(false));h.heading("Learning and code","Info","About learning",this::about);
        int n=total(),m=learned().size();
        h.add(h.tag(enabled()?"Local learning on":"Local learning paused"));h.gap(9);
        h.add(h.label("My auku_",31,h.fg,true));h.gap(5);
        h.hint(n+" ratings  ·  "+m+(m==1?" saved answer":" saved answers"));h.gap(14);
        h.pair("Process",this::process,"Edit my rules",()->edit("Personal",this::show));
        h.gap(14);
        h.option("Learn","Response style",topic+"  ·  See weights and feedback",this::model);
        h.option("Book","My answers","Teach, review or remove an exact answer",this::answers);
        h.option("Studio","auku_ source","View "+PROGRAMS.length+" nu_ programs",this::programs);
        h.option("Symbols","Edit learning code","Learn.nu  ·  Test, apply and undo",()->edit("Learn",this::show));
        h.section("Controls");
        h.option(enabled()?"Pause":"Play",enabled()?"Pause learning":"Resume learning",
            "Affects ratings and saved answers. Your custom code stays active.",()->{data.edit().putBoolean("enabled",!enabled()).apply();show();});
        if(data.contains("undo.subject"))h.option("Previous","Undo last rating",data.getString("undo.subject",""),()->{undo();show();});
        h.option("Close","Clear learning","Ratings, weights and saved answers",()->h.ask("Clear learning?",
            "Remove all saved answers and style weights from this phone? Your code and current conversation stay in place.",
            "Clear",()->{
                SharedPreferences.Editor e=data.edit();
                for(String k:data.getAll().keySet())if(k.startsWith("w.")||k.startsWith("count.")||k.startsWith("undo.")||k.startsWith("answer."))e.remove(k);
                e.apply();voted=false;show();
            }));
    }
    void model(){
        h.screen("weights",this::show);h.heading("Response style");
        h.add(h.tag(enabled()?"Learn.nu   /   live":"Learn.nu   /   paused"));
        h.gap(7);h.add(h.label(topic,29,h.fg,true));h.gap(7);
        h.hint("These percentages describe the style preference for this topic. They do not measure correctness.");h.gap(18);
        try{
            double[] weights=weights(topic);Learning.Prediction p=engine().predict(topic,weights);
            for(int i=0;i<4;i++){
                LinearLayout row=h.row();
                h.grow(row,h.label(Learning.STYLE[i],16,h.fg,p.index==i));
                row.addView(h.mono(String.format(Locale.ROOT,"%+.2f  ·  %.1f%%",weights[i],100*p.probability[i]),13,h.sub),h.lp(Home.AUTO,31));h.add(row);
                LinearLayout bar=h.row();bar.setWeightSum(1);bar.setBackground(h.shape(h.panel,8,0));
                View fill=new View(h);fill.setBackground(h.shape(p.index==i?h.accent:h.sub,8,0));
                bar.addView(fill,h.wt(8,(float)p.probability[i]));h.add(bar);h.gap(14);
            }
        }catch(Exception e){h.hint("Check your learning code.");}
        h.gap(6);
        h.add(h.pill("Change topic",false,()->new AlertDialog.Builder(h,h.dialogStyle())
            .setTitle("Topic").setItems(Learning.TOPICS,(box,i)->{topic=Learning.TOPICS[i];model();}).show()));
        h.gap(9);h.add(h.pill("Edit Learn.nu",true,()->edit("Learn",this::model)));
        if(data.contains("undo.subject")){h.gap(9);h.add(h.pill("Undo last rating",false,()->{undo();model();}));}
        h.gap(18);h.hint("Use Helpful or Improve after a local model reply. Learning starts from equal weights and updates only the selected topic.");
    }
    void answers(){
        h.screen("answers",this::show);h.heading("My answers","Plus","New answer",()->teach("","",this::answers));
        h.hint("A matching chat question gets your saved answer on this phone. Capitalisation and final punctuation are ignored. App commands still use the built-in controller.");h.gap(14);
        h.add(h.pill("Teach an answer",true,()->teach("","",this::answers)));h.gap(16);
        for(String key:learned()){
            String value=data.getString("answer."+key,"");
            String small=value.length()>80?value.substring(0,77)+"…":value;
            h.option("Book",key,small,()->teach(key,value,this::answers));
        }
    }
    void teach(String q,String answer,Runnable back){
        h.screen("teach",back);h.heading("Teach an answer");
        String initial=Learning.key(q);boolean existing=initial!=null&&data.contains("answer."+initial);
        EditText key=h.field(q,"Question to remember",true,700);
        key.setMinLines(2);key.setMaxLines(5);h.add(key);h.gap(12);
        EditText value=h.field(answer,"Your answer",true,2000);
        value.setMinLines(4);value.setMaxLines(10);h.add(value);h.gap(13);
        h.hint("Saving stores the question and answer in this app on this phone. Leave out passwords and private account details.");h.gap(18);
        h.add(h.pill("Save answer",true,()->{
            String k=Learning.key(key.getText().toString()),v=value.getText().toString().trim();
            if(k==null||v.isEmpty()){h.note("Enter a question and an answer.");return;}
            Runnable save=()->{
                SharedPreferences.Editor e=data.edit();
                if(existing&&!k.equals(initial))e.remove("answer."+initial);
                e.putString("answer."+k,v).apply();back.run();
            };
            if(data.contains("answer."+k)&&!k.equals(initial))
                h.ask("Replace saved answer?","An answer already exists for that question.","Replace",save);
            else save.run();
        }));
        if(existing){h.gap(11);h.add(h.pill("Forget this answer",false,()->h.ask("Forget this answer?","Remove the saved question and answer on this phone.","Forget",()->{
            data.edit().remove("answer."+initial).apply();back.run();
        })));}
    }
    void programs(){
        h.screen("programs",this::show);h.heading("auku_ source");
        h.hint("The active nu_ programs behind Home and auku_. Personal.nu and Learn.nu support live edits. A different signed build is needed for system actions.");h.gap(9);
        for(int i=0;i<PROGRAMS.length;i++){
            final String key=PROGRAMS[i];
            h.option(key.equals("Learn")?"Learn":"Studio",key+".nu",DESCRIPTIONS[i]+(own(key)!=null?"  ·  Custom":""),()->view(key,this::programs));
        }
    }
    void view(String key,Runnable back){
        h.studio.init();h.screen("program",back);h.heading(key+".nu");
        try{
            String src=source(key);
            h.add(h.tag(own(key)!=null?"My version":"Included with Home"));h.gap(12);
            if(key.equals("Learn")||key.equals("Personal")){
                h.add(h.pill("Edit "+key+".nu",true,()->edit(key,()->view(key,back))));h.gap(10);
            }
            h.pair("Save source",()->h.export(key+".nu",src.getBytes(StandardCharsets.UTF_8)),
                "Save symbols",()->h.export(key+".nus",h.studio.n.notation(src,true).getBytes(StandardCharsets.UTF_8)));
            h.gap(16);TextView value=h.result(src);value.setTextSize(13);
            h.gap(14);
            h.hint("Source data for the local VM. These programs take input fields from the host. Running an isolated copy without those fields may report a missing input.");
        }catch(IOException e){h.hint("The installed source file could not be opened.");}
    }
    Runnable editingBack;
    void edit(String key,Runnable back){
        if(!key.equals("Personal")&&!key.equals("Learn"))throw new IllegalArgumentException("Only local learning programs can be edited.");
        try{editSource=source(key);}catch(IOException ex){h.note("Source unavailable.");return;}
        editing=key;glyph=false;editingBack=back;verified=editInfo="";editor();
    }
    void editor(){
        h.studio.init();h.screen("profileEdit",editingBack);h.heading(editing+".nu","Info","Rule guide",()->about(true));
        h.add(h.tag(own(editing)==null?"Built-in version":"Custom version"));h.gap(9);
        h.hint(editing.equals("Learn")?"Change the training rate or how feedback is applied. Test a prediction before activating.":
            "Print response guidance, then an optional answer. Try changing the example question.");h.gap(14);
        EditText area=h.field(editSource,"Local nu_ program",true,16000);
        area.setTypeface(glyph?h.studio.symbols:h.regular);area.setTextSize(glyph?19:13);area.setLineSpacing(h.dp(2),1);
        area.setMinLines(9);area.setMaxLines(16);area.setSelection(0);h.add(area);
        h.gap(12);
        EditText question=h.field(testQuestion,"Test question",false,300);h.add(question);h.gap(11);
        TextView status=h.label(editInfo.isEmpty()?"Test a draft to enable Apply. No settings change during a test.":editInfo,14,h.sub,false);
        TextView apply=h.pill("Apply",true,this::apply);
        Runnable ready=()->{
            boolean ok=verified.equals(editSource)&&!verified.isEmpty();
            apply.setEnabled(ok);apply.setAlpha(ok?1:.42f);
        };
        Runnable changed=()->{
            verified=editInfo="";status.setText("Run a new test to apply this version.");ready.run();
        };
        h.edits(area,text->{editSource=text;changed.run();});h.edits(question,text->{testQuestion=text;changed.run();});
        LinearLayout row=h.row();h.grow(row,h.pill("Test draft",false,()->{
            h.hide();String draft=editSource,q=testQuestion;
            verified="";ready.run();
            if(Learning.key(q)==null){status.setText("Enter a test question.");return;}
            status.setText("Checking both notations and the feedback model…");
            h.work(()->{
                Learning e=build(editing,draft);
                int passed=e.validate();
                String kind=e.topic(q);Learning.Plan plan=e.plan(q,weights(kind));
                String value=plan.answer.isEmpty()?plan.guidance:plan.answer;
                if(editing.equals("Learn")){
                    double[] update=e.train(weights(kind),2,true);
                    Learning.Prediction p=e.predict(kind,update);
                    value=String.format(Locale.ROOT,"Steps after one sample rating · %.1f%% → %.1f%%",100*plan.pick.probability[2],100*p.probability[2]);
                }
                return passed+" checks passed  ·  "+kind+"\n\n"+value;
            },result->{
                if(!draft.equals(editSource)||!q.equals(testQuestion))return;
                verified=editSource;editInfo=result;status.setText(result);ready.run();
            },err->{verified="";status.setText(err);ready.run();});
        }));
        h.space(row,9);h.grow(row,apply);h.add(row);ready.run();
        h.gap(13);status.setTextIsSelectable(true);h.add(status);h.gap(17);
        h.pair(glyph?"Text":"Symbols",()->{
            glyph=!glyph;editSource=h.studio.n.notation(editSource,glyph);verified=editInfo="";editor();
        },"Save a copy",()->h.export(editing+(glyph?".nus":".nu"),editSource.getBytes(StandardCharsets.UTF_8)));
        h.gap(13);
        if(data.contains("prior."+editing)){
            h.option("Previous","Undo code change","Restore the previous tested version",()->{
                String old=data.getString("prior."+editing,"");
                if(old.isEmpty())return;
                install(old,false);
            });
        }
        h.option("Switch","Load original","Test and apply to restore it",()->{
            try{editSource=owner.program(editing);glyph=false;verified=editInfo="";editor();}
            catch(IOException e){h.note("Original unavailable.");}
        });
    }
    void apply(){
        if(verified.isEmpty()||!verified.equals(editSource))return;
        install(verified,true);
    }
    void install(String code,boolean keep){
        String key=editing;
        h.work(()->{
            Learning fresh=build(key,code);fresh.validate();return fresh;
        },fresh->{
            try{
                if(keep&&!verified.equals(code))return;
                SharedPreferences.Editor e=data.edit();
                if(keep)e.putString("prior."+key,source(key));else e.remove("prior."+key);
                if(owner.program(key).equals(code))e.remove("code."+key);else e.putString("code."+key,code);
                e.apply();current=fresh;h.note(keep?"Program active":"Previous version restored");
                editingBack.run();
            }catch(IOException ex){h.note("The source file is unavailable.");}
        },h::note);
    }
    void about(){about(false);}
    void about(boolean editingNow){
        h.screen("aboutLearning",editingNow?this::editor:this::show);h.heading("About learning");
        h.add(h.label("What changes",24,h.fg,true));h.gap(9);
        h.hint("auku_ is free to use on this device. The nu_ programs select commands, score reply styles and turn feedback into updates. One rating changes four numbers for the detected topic. You can pause, undo or clear learning.");
        h.section("Where answers come from");
        h.hint("The Qwen3 0.6B model generates chat text locally. Feedback adjusts the guidance auku_ gives it. The model weights, voice engine and Android permissions stay unchanged. Saved answers are only used for matching chat questions. Explicit web searches use online providers.");
        h.section("Editing the process");
        h.hint("Personal.nu gets the normalised question in slot 0, topic in 1, style number in 2 and guidance in 3. Print two strings. The first sets guidance. A non-empty second string replaces the model reply locally.");
        h.gap(10);h.hint("Learn.nu predicts with softmax and updates by a feedback gradient. Change the learning rate to tune how strongly a vote counts. Tests require four bounded weights and a probability distribution.");
        h.section("Runtime");
        h.hint("Live rules are local data-only nu_ programs with up to 768 instructions and forward branches. The runner accepts text and numbers. It has no direct access to contacts, accounts, apps or the internet. Use Studio for loops and subroutines.");
    }
}
