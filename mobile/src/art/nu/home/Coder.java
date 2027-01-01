// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.graphics.*;
import android.net.Uri;
import android.os.*;

import android.view.*;
import android.widget.*;
import java.util.*;
import java.util.regex.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import static android.view.Gravity.*;
import static art.nu.home.Translator.*;

/** Handles text fields, source documents, the isolated model and bounded nu_ VM. */
final class Coder {
    static final int PICK=157;
    final Auku owner;
    final Home h;
    final String[] drafts={"","","",""};
    String request="",mode="write",title="auku_",why="",explanation="",lastRun="",lastInfo="";
    int from=PY,to=NU,language=NU,serial;
    boolean fromStudio;
    Translator.Result result;
    LocalBrain brain;
    EditText input;
    TextView status,primary,notes;
    LinearLayout response;
    Coder(Auku a){owner=a;h=a.h;}
    Translator engine()throws IOException{
        Nu compiler=new Nu(h.getAssets().open("tokens.txt"));
        return new Translator(compiler,owner.packageProgram("Translate"),owner.packageProgram("Write"),owner.program("Write"));
    }
    void stop(){
        ++serial;
        if(brain!=null){brain.cancel();brain=null;}
    }
    void clear(){
        result=null;explanation=lastRun=lastInfo=why="";title="auku_";
    }
    void studio(String text,boolean glyph){
        fromStudio=true;from=glyph?SYMBOLS:NU;to=PY;drafts[from]=text;
        clear();mode="convert";show();
    }
    static int language(String name){
        if(name.matches("python3?|py"))return PY;
        if(name.matches("js|javascript"))return JS;
        if(name.matches("symbols?|glyphs?|nus"))return SYMBOLS;
        return NU;
    }
    void request(String task,String text,String rest){
        fromStudio=false;clear();
        Matcher langs=Pattern.compile("(?i)(?<![\\p{L}\\p{N}_])(nu_?|new|symbols?|glyphs?|nus|python3?|javascript|js|py)(?![\\p{L}\\p{N}_])").matcher(text);
        List<Integer> ids=new ArrayList<>();int first=-1;
        while(langs.find()){if(first<0)first=langs.start();ids.add(language(langs.group(1).toLowerCase(Locale.ROOT)));}
        String plain=Command.plain(text);
        if(task.equals("write-code")){
            to=ids.isEmpty()?NU:ids.get(ids.size()-1);
            request=rest.trim().isEmpty()?text:rest.trim();mode="write";show();
            if(!request.trim().isEmpty())write(false);
            return;
        }
        mode="convert";
        if(ids.size()>=2){from=ids.get(0);to=ids.get(ids.size()-1);}
        else if(ids.size()==1){
            int id=ids.get(0);
            boolean target=plain.substring(0,Math.min(plain.length(),Math.max(0,first))).trim().matches(".*\\b(?:to|into)$");
            if(target){to=id;from=to==NU||to==SYMBOLS?PY:NU;}
            else{from=id;to=from==NU||from==SYMBOLS?PY:NU;}
        }else{from=PY;to=NU;}
        if(from==to)to=from==NU?PY:NU;
        if(task.equals("explain-code")||task.equals("fix-code"))mode="explain";
        show();
        if(task.equals("fix-code"))status.setText("Paste the program and tap Suggest a fix.");
    }
    void open(String tab){
        fromStudio=false;
        if(!tab.isEmpty()&&!mode.equals(tab)){clear();mode=tab;}
        show();
    }
    void tab(String name){
        if(!mode.equals(name)){
            mode=name;
            if(from==to)to=from==NU?PY:NU;
            clear();
        }
        show();
    }
    void show(){
        h.studio.init();
        h.screen("code",()->{if(fromStudio)h.studio.editor();else owner.open(false);});
        h.heading("Code with auku_","Info","Coding guide",this::guide);
        LinearLayout tabs=h.row();
        for(String key:new String[]{"write","convert","explain"}){
            String label=key.equals("write")?"Write":key.equals("convert")?"Convert":"Explain";
            TextView control=h.pill(label,mode.equals(key),()->tab(key));
            h.pad(control,4,8);control.setTextSize(14);
            if(tabs.getChildCount()>0)h.space(tabs,7);h.grow(tabs,control);
        }
        h.add(tabs);h.gap(21);
        boolean write=mode.equals("write"),convert=mode.equals("convert");
        if(write){
            h.add(h.label("What should it do?",23,h.fg,true));h.gap(12);
            input=h.field(request,"Try “print the first 8 Fibonacci numbers”",true,1100);
            input.setMinLines(3);input.setMaxLines(6);h.add(input);h.gap(12);
            h.edits(input,s->{request=s;changed();});
            LinearLayout row=h.row();h.grow(row,selector("Write in",to,false));h.space(row,9);
            TextView samples=h.pill("Examples",false,this::examples);h.grow(row,samples);h.add(row);
        }else{
            LinearLayout row=h.row();h.grow(row,selector("From",from,true));
            if(convert){
                h.space(row,6);
                row.addView(h.icon("Switch","Swap languages",this::swap),h.lp(44,44));
                h.space(row,6);h.grow(row,selector("To",to,false));
            }else{
                h.space(row,10);h.grow(row,h.pill("Open file",false,this::pick));
            }
            h.add(row);h.gap(13);
            LinearLayout info=h.row();
            h.grow(info,h.tag("Source"));
            if(convert)info.addView(h.icon("Folder","Open file",this::pick),h.lp(43,43));
            h.space(info,8);
            info.addView(h.icon("Studio","Load sample",this::sample),h.lp(43,43));
            h.add(info);h.gap(9);
            input=h.field(drafts[from],"Paste "+NAMES[from]+" code",true,MAX);input.setMinLines(6);input.setMaxLines(13);
            input.setTypeface(from==SYMBOLS?h.studio.symbols:h.regular);
            input.setTextSize(from==SYMBOLS?20:14);input.setLineSpacing(h.dp(3),1f);input.setSelection(0);
            h.add(input);
            h.edits(input,s->{drafts[from]=s;changed();});
        }
        h.gap(14);
        primary=h.pill(write?"Write code":convert?"Convert code":"Explain code",true,()->{
            if(brain!=null){stop();reset("Stopped");return;}
            if(write)write(false);
            else if(convert)convert();
            else describe(false);
        });h.add(primary);
        if(!write&&!convert){h.gap(9);h.add(h.pill("Suggest a fix",false,()->describe(true)));}
        h.gap(11);
        status=h.label(lastInfo.isEmpty()?(write?"Examples and AI drafts stay on this phone.":"Local only  ·  Python and JavaScript are never run here."):lastInfo,13,h.sub,false);
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        h.add(status);
        response=h.col();h.add(response);
        if(result!=null)display(false);else if(!explanation.isEmpty())reply(explanation,false);
        h.gap(18);h.rule(h.body);
        h.option("Shield","Supported code","Examples, limits and how to run safely",this::guide);
    }
    void changed(){
        stop();
        if(h.current!=null){h.current.cancel(true);h.current=null;}
        clear();if(response!=null)response.removeAllViews();
        if(status!=null)reset("On device");
    }
    LinearLayout selector(String label,int id,boolean source){
        LinearLayout l=h.row();h.pad(l,11,9);l.setMinimumHeight(h.dp(58));
        LinearLayout words=h.col();h.add(words,h.label(label,11,h.sub,true));h.space(words,4);
        h.add(words,h.label(NAMES[id],h.width()<370?13:15,h.fg,true));h.grow(l,words);
        l.addView(h.glyph("Next",15,h.accent),h.lp(18,26));
        h.button(l,label+" "+NAMES[id],h.panel,17,h.line,()->select(source));
        return l;
    }
    AlertDialog.Builder dialog(){
        return new AlertDialog.Builder(h,h.dialogStyle());
    }
    void select(boolean source){
        final int generation=h.generation;
        dialog().setTitle(source?"Source language":"Output language").setItems(NAMES,(d,i)->{
            if(generation!=h.generation)return;
            if(source){
                if(i==to)to=from;from=i;
            }else{
                if(!mode.equals("write")&&i==from)from=to;to=i;
            }
            clear();show();
        }).show();
    }
    void swap(){
        if(result!=null&&language==to)drafts[to]=result.text;
        int old=from;from=to;to=old;clear();show();
    }
    void examples(){
        try{
            Translator e=engine();String[] labels=e.examples().toArray(new String[0]);
            int generation=h.generation;
            dialog().setTitle("Starter programs").setItems(labels,(d,i)->{
                if(h.generation!=generation)return;
                request=labels[i];input.setText(request);input.setSelection(request.length());
                try{recipe(e.draft("",i));}catch(RuntimeException err){reset(err.getMessage());}
            }).show();
        }catch(IOException|RuntimeException ex){reset("The examples are unavailable.");}
    }
    void sample(){
        Runnable replace=()->{
            String py="total = 0\nfor i in range(1, 6):\n    total += i * i\nprint(total)\n";
            String js="let total = 0;\nfor (let i=1; i<=5; i++) {\n    total += i * i;\n}\nconsole.log(total);\n";
            String a="push 12\nsquare\nprint\nhalt\n";
            String source=from==PY?py:from==JS?js:h.studio.n.notation(a,from==SYMBOLS);
            input.setText(source);input.setSelection(0);
        };
        if(input.length()==0)replace.run();else h.ask("Load a sample?","This replaces the text in the source field.","Load",replace);
    }
    void reset(String message){
        primary.setEnabled(true);primary.setAlpha(1);primary.setText(mode.equals("write")?"Write code":mode.equals("convert")?"Convert code":"Explain code");
        primary.setContentDescription(primary.getText());
        status.setText(message);lastInfo=message;
    }
    void start(String label){
        stop();clear();h.hide();response.removeAllViews();status.setText(label);
        primary.setEnabled(false);primary.setAlpha(.54f);
    }
    void write(boolean useModel){
        if(request.trim().isEmpty()){h.keyboard(input);return;}
        start("Looking for an example…");
        owner.profile.begin("write-code",false);
        owner.profile.step("Write.nu",useModel?"Requested an AI draft.":"Checked the local example library.");
        String q=request;
        h.work(()->useModel?Collections.<Object>emptyList():engine().draft(q),a->{
            if(a.isEmpty()||a.get(0).equals(""))generate(2,q);
            else recipe(a);
        },this::reset);
    }
    void recipe(List<Object> a){
        if(a.get(1).equals("")){reset((String)a.get(2));return;}
        start("Compiling the example…");title=(String)a.get(0);why=(String)a.get(2);
        compile(NU,to,(String)a.get(1),"Matched example  ·  "+title,false);
    }
    void convert(){
        if(drafts[from].trim().isEmpty()){h.keyboard(input);return;}
        start("Converting on this phone…");owner.profile.begin("convert-code",false);compile(from,to,drafts[from],"Converted on this phone",false);
    }
    void compile(int source,int target,String program,String label,boolean model){
        final int turn=serial;
        h.work(()->engine().convert(source,target,program),r->{
            if(turn!=serial)return;
            owner.profile.step("Translate.nu","Converted "+NAMES[source]+" to "+NAMES[target]+".");
            owner.profile.step("Compiler","Checked text and symbol forms. Bytecode · "+r.code.length+" bytes.");
            language=target;result=r;reset(label);display(true);
        },error->{
            if(turn!=serial)return;
            if(model){
                reset("Draft needs editing  ·  "+error);explanation=program;
                reply(program,true);
                h.space(response,11);
                h.add(response,h.pill("Edit as Python",false,()->use(PY,program)));
            }else reset(error);
        });
    }
    void describe(boolean repair){
        if(drafts[from].trim().isEmpty()){h.keyboard(input);return;}
        String code=drafts[from];int language=from;
        start("Reading the program…");
        owner.profile.begin(repair?"fix-code":"explain-code",false);
        if(code.length()>2500){reset("Select a smaller example of up to 2,500 characters for AI help.");return;}
        h.work(()->{
            try{
                if(language<2){
                    String p=engine().convert(language,PY,code).text;
                    if(p.length()>2500)throw new IllegalArgumentException("Select a shorter program.");
                    return "Python equivalent of the nu_ program\n"+p;
                }
                return NAMES[language]+"\n"+code;
            }catch(IllegalArgumentException ex){
                if(!repair)throw ex;
                return NAMES[language]+" · "+ex.getMessage()+"\n"+h.studio.n.notation(code,false);
            }
        },s->generate(repair?4:3,s),this::reset);
    }
    static String strip(String text){
        String s=text.trim();
        if(s.startsWith("```")){
            int a=s.indexOf('\n'),b=s.indexOf("```",Math.max(3,a+1));
            if(a>0)s=s.substring(a+1,b<0?s.length():b);
        }
        return s.trim();
    }
    void generate(int purpose,String text){
        String instruction;
        try{instruction=engine().instructions(purpose);}
        catch(Exception ex){reset("The coding program is unavailable.");return;}
        final int turn=serial,generation=h.generation;
        primary.setEnabled(true);primary.setAlpha(1);primary.setText("Stop");primary.setContentDescription("Stop");
        status.setText("Starting the local model…");
        final int target=purpose==4?from:to;
        TextView stream=h.mono("",14,h.fg);h.space(response,12);h.add(response,stream);
        brain=new LocalBrain(h,(answer,message,done)->{
            if(turn!=serial||h.generation!=generation)return;
            status.setText(message);stream.setText(answer);
            if(!done)return;
            brain=null;response.removeAllViews();
            String body=strip(answer);
            if(body.isEmpty()){reset(message);return;}
            if(purpose==3){
                reset("AI explanation  ·  Check the details");explanation=body;reply(body,true);return;
            }
            title="auku_ draft";why="Local model draft. Check the logic and inputs before you run or export it.";
            primary.setEnabled(false);primary.setAlpha(.54f);
            compile(PY,target,body,"AI draft  ·  Compiled to nu_",true);
        });
        owner.profile.step("Qwen3 0.6B","Selected local coding instructions from Write.nu.");
        brain.code(instruction,text);
    }
    void reply(String text,boolean scroll){
        response.removeAllViews();h.space(response,15);
        TextView t=h.label(text,16,h.fg,false);t.setLineSpacing(h.dp(4),1);t.setTextIsSelectable(true);
        h.add(response,t);if(scroll)bring(response);
    }
    void bring(View v){
        ScrollView parent=h.scroll;
        parent.post(()->{if(v.isAttachedToWindow()&&h.scroll==parent)parent.smoothScrollTo(0,Math.max(0,response.getTop()-h.dp(30)));});
    }
    static String savings(int a,int b){
        return String.format(Locale.ROOT,"%.1f%% %s",100D*Math.abs(a-b)/Math.max(1,a),b<=a?"smaller":"larger");
    }
    void display(boolean scroll){
        response.removeAllViews();h.space(response,19);
        final Translator.Result r=result;
        LinearLayout row=h.row();h.grow(row,h.label(NAMES[language],21,h.fg,true));
        row.addView(h.icon("Save","Export source",()->h.export("auku_"+EXT[language],r.text.getBytes(StandardCharsets.UTF_8))),h.lp(45,45));
        h.space(row,8);row.addView(h.icon("Switch","Use as input",()->use(language,r.text)),h.lp(45,45));
        h.add(response,row);h.space(response,10);
        if(!why.isEmpty()){h.add(response,h.label(why,14,h.sub,false));h.space(response,11);}
        if(r.fallthrough){
            h.add(response,h.label("Includes a stack and program counter for jumps or function calls.",13,h.sub,false));h.space(response,9);
        }
        ScrollView viewer=new ScrollView(h);viewer.setNestedScrollingEnabled(true);
        viewer.setBackground(h.shape(h.panel,19,h.line));viewer.setFillViewport(false);
        TextView source=h.mono(r.text.trim(),14,h.fg);
        h.pad(source,14,14);source.setLineSpacing(h.dp(3),1f);source.setTextIsSelectable(true);
        if(language==SYMBOLS){source.setTypeface(h.studio.symbols);source.setTextSize(20);}
        viewer.addView(source,new FrameLayout.LayoutParams(Home.ALL,Home.AUTO));
        viewer.setOnTouchListener((v,e)->{
            if(e.getActionMasked()==MotionEvent.ACTION_DOWN&&(v.canScrollVertically(-1)||v.canScrollVertically(1)))v.getParent().requestDisallowInterceptTouchEvent(true);
            return false;
        });
        int rows=r.text.trim().split("\n").length;
        response.addView(viewer,h.lp(Home.ALL,rows<=8?Home.AUTO:Math.min(324,Math.max(172,h.height()/3))));
        h.space(response,12);
        LinearLayout actions=h.row();
        h.grow(actions,h.pill("Copy",false,()->copy(r.text)));h.space(actions,9);
        h.grow(actions,h.pill("Run nu_",true,()->run(r)));h.add(response,actions);
        h.space(response,11);
        notes=h.label(lastRun,15,h.fg,false);notes.setTextIsSelectable(true);
        notes.setVisibility(lastRun.isEmpty()?View.GONE:View.VISIBLE);notes.setTypeface(h.regular);
        notes.setBackground(h.shape(h.panel,15,h.line));h.pad(notes,14,13);h.add(response,notes);
        h.space(response,8);
        h.add(response,h.tile("Studio","Open in Studio","Edit, run or save the nu_ program","Next",()->{
            Runnable load=()->h.studio.load(title,language==SYMBOLS?r.text:r.source);
            if(!h.studio.draft.trim().isEmpty()&&!h.studio.draft.equals(r.source))
                h.ask("Use this program in Studio?","This replaces the open editor draft. Saved tools stay in your library.","Use program",load);
            else load.run();
        }));
        h.space(response,16);h.add(response,h.tag("Program size"));h.space(response,10);
        int length=bytes(r.source);
        h.add(response,h.label(savings(length,r.code.length),25,h.fg,true));h.space(response,5);
        h.add(response,h.label("Compiled code compared with nu_ text",13,h.sub,false));
        h.space(response,15);
        measure("nu_ text",length,length);measure("Symbols",bytes(h.studio.n.notation(r.source,true)),length);
        measure("Bytecode",r.code.length,length);measure("Smallest export",r.packed.length,length);
        h.space(response,6);
        h.add(response,h.tile("Save","Save bytecode",r.packed.length+" bytes  ·  .nub","Next",()->h.export("auku_.nub",r.packed)));
        if(mode.equals("write")&&!title.equals("auku_ draft")){
            h.space(response,8);h.add(response,h.pill("Try an AI draft instead",false,()->write(true)));
        }
        h.add(response,h.tile("Learn","View process","See the programs auku_ used","Next",owner.profile::process));
        if(scroll)bring(response);
    }
    void measure(String name,int bytes,int full){
        LinearLayout info=h.row();h.grow(info,h.label(name,14,h.fg,false));
        info.addView(h.mono(bytes+" B",13,h.sub),h.lp(Home.AUTO,24));h.add(response,info);
        h.space(response,4);
        LinearLayout bar=h.row();bar.setBackground(h.shape(h.panel,4,0));
        View fill=new View(h);fill.setBackground(h.shape(h.accent,4,0));
        bar.setWeightSum(1);bar.addView(fill,h.wt(5,Math.min(1f,(float)bytes/Math.max(1,full))));
        h.add(response,bar);h.space(response,9);
    }
    void copy(String text){
        ClipData clip=ClipData.newPlainText("auku_ code",text);
        if(Build.VERSION.SDK_INT>=33){
            PersistableBundle flags=new PersistableBundle();
            flags.putBoolean(ClipDescription.EXTRA_IS_SENSITIVE,true);clip.getDescription().setExtras(flags);
        }
        h.getSystemService(ClipboardManager.class).setPrimaryClip(clip);
        if(Build.VERSION.SDK_INT<33)h.note("Code copied");
    }
    void run(Translator.Result r){
        notes.setText("Running nu_ locally…");notes.setVisibility(View.VISIBLE);
        int turn=serial;
        h.work(()->Lab.show(h.studio.n.run(r.code)),out->{
            if(turn==serial){lastRun=out;notes.setText(out);owner.profile.step("nu_ VM","Ran the compiled version after a tap.");bring(notes);}
        },error->{if(turn==serial){lastRun=error;notes.setText(error);}});
    }
    void use(int lang,String value){
        Runnable apply=()->{from=lang;to=lang<2?PY:NU;drafts[from]=value;clear();mode="convert";show();};
        if(!drafts[lang].isEmpty()&&!drafts[lang].equals(value))
            h.ask("Use this output?","This replaces the current "+NAMES[lang]+" input.","Use output",apply);
        else apply.run();
    }
    void guide(){
        h.screen("codingGuide",this::show);h.heading("Coding guide");
        h.add(h.label("Write · convert · check",23,h.fg,true));h.gap(12);
        h.hint("Ask for a small program, choose an example, or paste source. Use the folder to read a UTF-8 document. The pencil loads a sample.");
        h.section("Supported input");
        h.hint("nu_ text and symbols use the Studio compiler. Python 3 and JavaScript support a subset with assignments, strings, lists, arithmetic, print or console.log, conditions, while, range, counted for loops and simple local functions. JavaScript blocks need braces. Use spaces in Python.");
        h.section("Limits");
        h.hint("Use small, finite numbers and one value per print. Imported libraries, arbitrary APIs, implicit conversions, classes, complex scopes and asynchronous code are outside the subset. Integer limits, Unicode indexing, rounding and output formatting can differ. Check the result before reuse.");
        h.section("Run and export");
        h.hint("Run nu_ executes only the nu_ version. It has no Android actions or network access and stops at one million steps. The save icon exports source. Bytecode saves the shorter of the plain and compressed mobile formats. Measurements exclude the runtime and assets.");
        h.section("Privacy");
        h.hint("The local model can make mistakes. Its drafts and explanations never trigger commands. Fields remain in this session until you leave the app or replace them. Use Studio to keep a program. Clipboard and exported files are handled by Android.");
        h.gap(18);h.add(h.pill("Back to code",true,this::show));
    }
    void pick(){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
        try{h.startActivityForResult(i,PICK);}catch(RuntimeException e){h.note("Document picker unavailable.");}
    }
    void picked(Intent intent){
        if(!"code".equals(h.page)||intent==null||intent.getData()==null)return;
        Uri uri=intent.getData();
        if(!ContentResolver.SCHEME_CONTENT.equals(uri.getScheme())){reset("Select a document from Android Files.");return;}
        h.work(()->{
            String content=Home.read(h.getContentResolver().openInputStream(uri),131072);
            Nu.valid(!content.contains("\u0000")&&!content.contains("\ufffd")&&content.length()<=MAX,"Choose a UTF-8 source file up to 64,000 characters.");
            return content;
        },source->{
            Runnable put=()->{input.setText(source);input.setSelection(0);};
            if(input.length()==0)put.run();else h.ask("Replace this source?","Only the current input changes.","Replace",put);
        },e->reset("Choose a UTF-8 source file up to 64,000 characters."));
    }
}
