// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.graphics.*;
import android.os.*;
import android.text.*;
import android.util.AtomicFile;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.util.regex.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import org.json.*;
import static android.view.Gravity.*;
import static art.nu.home.Nu.valid;

/** Tools are data in the bounded nu_ VM. No installation, shell or host API. */
final class Lab {
    final Home h;
    final File saved;
    Nu n;
    JSONObject examples;
    Typeface symbols,geometry;
    String draft="# @input sample\npush 12\narc:relu-square\nprint\nhalt\n",name="Twelve";
    String dataset=Learn.SET,pointX="0.75",pointY="0.85";
    String last="",catalogSearch="";
    boolean glyph;
    byte[] compiled;
    EditText source;
    static final Pattern NAME=Pattern.compile("[a-zA-Z0-9][a-zA-Z0-9 _-]{0,39}");
    Lab(Home h){
        this.h=h;saved=new File(h.getFilesDir(),"tools");
    }
    void saveState(Bundle b){
        b.putString("source",draft);b.putString("name",name);
        b.putString("training",dataset);b.putString("pointX",pointX);b.putString("pointY",pointY);
    }
    void restore(Bundle b){
        draft=b.getString("source",draft);name=b.getString("name",name);dataset=b.getString("training",dataset);
        pointX=b.getString("pointX",pointX);pointY=b.getString("pointY",pointY);
    }
    synchronized void init() {
        if(n!=null)return;
        try{
            Nu engine=new Nu(h.getAssets().open("tokens.txt"));
            examples=new JSONObject(Home.read(h.getAssets().open("examples.json"),180000));
            JSONArray all=examples.getJSONArray("symbols");
            if(all.length()!=84)throw new IOException();
            for(int i=0;i<59;i++){
                JSONObject o=all.getJSONObject(i);
                engine.canonical(o.getInt("id"),o.getString("canonical"));
            }
            symbols=Typeface.createFromAsset(h.getAssets(),"NuSymbols.ttf");
            geometry=Typeface.createFromAsset(h.getAssets(),"NuGeometry.ttf");
            n=engine;
        }catch(IOException|JSONException x){throw new IllegalStateException("The language pack is incomplete");}
    }
    String check()throws Exception{
        init();
        String core=NuTest.check(n,h.getAssets().open("reference.tsv"))+"\n"+Learn.check(n);
        String program="";
        JSONArray list=examples.getJSONArray("policies");
        for(int i=0;i<list.length();i++){
            JSONObject x=list.getJSONObject(i);
            if(x.getString("name").equals("Weave.nu"))program=x.getString("source");
        }
        try(DataInputStream in=new DataInputStream(new BufferedInputStream(h.getAssets().open("weave.bin")))){
            for(int i=0;i<168;i+=12){
                Map<String,String> input=new HashMap<>();
                input.put("first",String.valueOf(i));input.put("count","12");
                List<Object> out=n.run(n.compile(program,input));
                valid(out.size()==12*243,"Wallpaper size");
                for(Object value:out){
                    float cached=in.readFloat();
                    valid(Math.abs(cached-((Number)value).doubleValue())<.00003,"Wallpaper mismatch");
                }
            }
            valid(in.read()<0,"Trailing wallpaper points");
        }
        return core+"\nPASS  Weave.nu · 168 bands, 20,328 points";
    }
    void open(){
        init();h.screen("studio",h::home);h.heading("nu_ Studio","Plus","New program",()->load("New tool","push 1\nprint\nhalt\n"));
        h.add(h.tag("Build on this phone"));h.gap(8);
        h.add(h.label("AI apps",33,h.fg,true));h.gap(6);
        h.hint("Train a small model or write a program. Both compile to portable nu_ bytecode.");
        h.gap(15);h.add(h.pill("Train a classifier",true,this::trainer));h.gap(9);
        h.add(h.pill("Open code editor",false,this::editor));
        h.gap(9);h.add(h.pill("Code with auku_",false,()->h.auku.coder.open("write")));
        h.section("Library");
        h.option("Folder","My tools",names().size()+" saved on this device",this::tools);
        h.option("Symbols","84 symbols","59 instructions and 25 geometric forms",this::catalog);
        h.option("Studio","Examples","5 programs and 13 OS previews",this::examples);
        h.option("Shield","Check the compiler","Compare against the desktop SDK",h::health);
        h.gap(12);h.hint("VM5 and VM6  ·  Up to 1 million steps per run");
    }
    void trainer(){
        init();h.screen("trainer",this::open);h.heading("Train a classifier","Info","Training guide",this::trainingHelp);
        h.hint("Teach the model which pairs belong to class 1. Enter x, y and a label of 0 or 1 on each line.");
        h.section("Training rows");
        EditText data=h.field(dataset,"x  y  class",true,30000);data.setTypeface(h.regular);
        data.setTextSize(15);data.setMinLines(5);data.setMaxLines(10);data.setSelection(0);
        h.edits(data,s->dataset=s);h.add(data);
        h.section("Try a new pair");
        LinearLayout points=h.row();
        EditText one=h.field(pointX,"x",false,40),two=h.field(pointY,"y",false,40);
        h.edits(one,s->pointX=s);h.edits(two,s->pointY=s);
        h.grow(points,one);h.space(points,10);h.grow(points,two);h.add(points);h.gap(15);
        TextView result=h.label("",14,h.sub,false);
        h.add(h.pill("Train and compile",true,()->{
            h.hide();String training=dataset,x=pointX,y=pointY;
            result.setText("Training…");
            h.work(()->{
                Learn fit=new Learn(training,x,y);
                byte[] program=n.compile(fit.source);n.run(program);
                return fit;
            },this::score,reason->{result.setText(reason);h.bottom();});
        }));
        h.gap(12);h.add(result);h.gap(7);
        h.add(h.pill("Load sample rows",false,()->{
            dataset=Learn.SET;pointX="0.75";pointY="0.85";trainer();
        }));
    }
    void trainingHelp(){
        h.screen("training-help",this::trainer);h.heading("Training guide");
        h.add(h.label("Two inputs, one score",26,h.fg,true));h.gap(13);
        h.hint("Each row is a labelled observation. For example, x and y could be sensor readings. A 1 marks a signal and a 0 marks background noise.");
        h.gap(17);h.result("0.1  0.3  0\n0.7  0.9  1");h.gap(17);
        h.hint("Enter up to 512 rows including both classes. Studio standardises each input and fits a logistic regression. The compiled program uses dot3 and sigmoid to estimate the chance of class 1.");
        h.gap(16);h.hint("Training accuracy uses the same rows the model learned from. Test it on other examples before relying on its predictions.");
        h.gap(22);h.add(h.pill("Back to training",true,this::trainer));
    }
    void score(Learn a){
        h.screen("score",this::trainer);h.heading("Classifier");
        byte[] raw=n.compile(a.source);
        double value=(Double)n.run(raw).get(0);
        h.add(h.tag("Estimated probability of class 1"));h.gap(12);
        h.add(h.label(String.format(Locale.ROOT,"%.2f%%",value*100),52,h.accent,true));h.gap(9);
        h.hint("Class "+(value>=.5?"1":"0")+" at the 50% threshold. "+a.correct+" of "+a.samples+" training examples matched. These are training results only.");
        h.gap(22);h.add(h.pill("Edit compiled app",true,()->load("Classifier",a.source)));
        h.gap(10);h.add(h.pill("Try another pair",false,this::trainer));
        h.section("nu_ source   /   "+raw.length+" bytes compiled");
        h.result(a.source);
    }
    void load(String title,String program){
        draft=program;name=title.replaceFirst("[.]nu$","").replaceAll("[^a-zA-Z0-9 _-]"," ");
        name=name.substring(0,Math.min(40,name.length())).trim();
        glyph=program.matches("(?s).*[\\ue000-\\ue1ff].*");compiled=null;last="";editor();
    }
    static String show(List<Object> out){
        StringBuilder b=new StringBuilder();
        for(Object value:out){
            if(b.length()>0)b.append('\n');
            b.append(value.toString());
            if(b.length()>5000){b.setLength(5000);b.append("\n…  Output shortened for display");break;}
        }
        return b.length()==0?"Finished without output":b.toString();
    }
    void editor(){
        init();h.screen("editor",this::open);h.heading("Code editor","Symbols","Insert symbol",()->symbols(true));
        EditText title=h.field(name,"Tool name",false,40);h.edits(title,s->name=s);h.add(title);
        h.gap(12);
        LinearLayout modes=h.row();
        h.grow(modes,h.pill(glyph?"Text":"Glyphs",false,()->{
            glyph=!glyph;draft=n.notation(draft,glyph);editor();
        }));
        h.space(modes,9);h.grow(modes,h.pill("Insert",false,()->symbols(true)));h.add(modes);h.gap(10);
        source=h.field(draft,"nu_ source",true,64000);source.setMinLines(6);source.setMaxLines(16);
        source.setTypeface(glyph?symbols:h.regular);source.setTextSize(glyph?22:15);
        source.setLineSpacing(h.dp(3),1f);source.setSelection(0);
        h.edits(source,s->{draft=s;compiled=null;last="";});
        h.add(source);h.gap(12);
        h.add(h.pill("Compile and run",true,()->run(Collections.emptyMap())));
        h.gap(10);h.add(h.pill("Ask auku_ about this code",false,()->h.auku.coder.studio(draft,glyph)));
        h.gap(10);h.pair("Inputs",this::inputs,"Save tool",this::save);
        h.gap(13);TextView msg=h.result(last.isEmpty()?"Output will appear here.":last);msg.setTag("out");
        h.gap(12);h.pair("Export .nu",()->export(false),"Export .nub",()->export(true));
        h.gap(13);h.hint("Use # @input name above a push line to add a field. Runs stay inside this app.");
    }
    void feedback(String message){
        last=message;
        TextView v=h.body.findViewWithTag("out");
        if(v!=null){v.setText(message);v.post(()->{if(v.getParent()!=null)h.scroll.smoothScrollTo(0,Math.max(0,v.getTop()-h.dp(170)));});}
        else h.note(message);
    }
    void run(Map<String,String> args){
        h.hide();String program=draft;
        feedback("Compiling…");
        h.work(()->{
            byte[] binary=n.compile(program,args);
            String result=show(n.run(binary));
            return new Object[]{binary,result};
        },v->{
            if(!draft.equals(program))return;
            byte[] bytes=(byte[])v[0];compiled=args.isEmpty()?bytes:null;
            feedback(new String(bytes,0,3,StandardCharsets.US_ASCII)+"  ·  "+bytes.length+" bytes"+(args.isEmpty()?"":"  ·  custom input")+"\n\n"+v[1]);
        },error->feedback("Could not run\n"+error));
    }
    void inputs(){
        init();
        final Map<String,EditText> fields=new LinkedHashMap<>();
        Map<String,String> defaults=new LinkedHashMap<>();
        String id=null;
        try{
            n.compile(draft);
            for(String raw:n.notation(draft,false).split("\\r?\\n")){
                String s=raw.trim();
                if(s.startsWith("# @input "))id=s.substring(9);
                else if(id!=null&&!s.isEmpty()&&!s.startsWith("#")){
                    defaults.put(id,s.split("\\s+",2)[1]);id=null;
                }
            }
        }catch(IllegalArgumentException err){feedback(err.getMessage());return;}
        if(defaults.isEmpty()){feedback("Add # @input sample above a push line to edit its value here.");return;}
        if(defaults.size()>32){feedback("The input form supports 32 values. You can edit other defaults directly.");return;}
        h.screen("inputs",this::editor);h.heading("Inputs");
        h.hint("Keep the original type. Enter 1.0 for a decimal and 1 for an integer. A custom run leaves the source unchanged.");
        for(String key:defaults.keySet()){
            h.section(key);EditText f=h.field(defaults.get(key),key,false,4096);fields.put(key,f);h.add(f);
        }
        h.gap(18);h.add(h.pill("Run with inputs",true,()->{
            Map<String,String> values=new HashMap<>();
            fields.forEach((key,field)->values.put(key,field.getText().toString()));
            editor();run(values);
        }));
    }
    String safeName(){
        String s=name.trim();
        valid(NAME.matcher(s).matches(),"Use 1–40 letters, numbers, spaces, _ or - in the name");return s;
    }
    void export(boolean bytecode){
        try{
            String file=safeName();
            h.export(file+(bytecode?".nub":".nu"),bytecode?n.compile(draft):draft.getBytes(StandardCharsets.UTF_8));
        }catch(IllegalArgumentException e){feedback(e.getMessage());}
    }
    List<String> names(){
        List<String> out=new ArrayList<>();
        String[] files=saved.list();
        if(files!=null)for(String fn:files)if(fn.endsWith(".json")){
            String s=fn.substring(0,fn.length()-5);if(NAME.matcher(s).matches())out.add(s);
        }
        out.sort(String.CASE_INSENSITIVE_ORDER);return out;
    }
    File file(String title){
        valid(NAME.matcher(title).matches(),"Invalid name");return new File(saved,title+".json");
    }
    void save(){
        try{
            String title=safeName();String program=draft;File f=file(title);
            Runnable save=()->h.work(()->{
                byte[] raw=n.compile(program);n.run(raw);
                valid(f.exists()||names().size()<100,"Up to 100 saved tools");
                if(!saved.isDirectory()&&!saved.mkdirs())throw new IOException("Storage unavailable");
                JSONObject item=new JSONObject().put("source",program).put("nub",Base64.getEncoder().encodeToString(raw));
                byte[] data=item.toString().getBytes(StandardCharsets.UTF_8);
                valid(data.length<=1048576,"Tool too large");
                AtomicFile target=new AtomicFile(f);FileOutputStream stream=target.startWrite();
                try{stream.write(data);target.finishWrite(stream);}
                catch(IOException e){target.failWrite(stream);throw e;}
                return "Saved "+title+" in My tools\n"+raw.length+" bytes compiled";
            },this::feedback,this::feedback);
            if(f.exists())h.ask("Replace "+title+"?","This replaces its saved source and bytecode.","Replace",save);else save.run();
        }catch(IllegalArgumentException e){feedback(e.getMessage());}
    }
    void tools(){
        init();h.screen("tools",this::open);h.heading("My tools","Plus","New tool",()->load("New tool","push 1\nprint\nhalt\n"));
        List<String> names=names();
        h.hint(names.isEmpty()?"No saved tools. Open Studio and choose Save tool in the code editor.":"Open a tool to run or edit it. Each tool stays private until you export it.");
        h.gap(13);
        for(String title:names)h.option("Play",title,null,()->tool(title));
    }
    void tool(String title){
        h.screen("tool",this::tools);h.heading(title);
        try{
            File f=file(title);
            JSONObject json=new JSONObject(Home.read(new AtomicFile(f).openRead(),1048576));
            String program=json.getString("source");
            byte[] raw=Base64.getDecoder().decode(json.getString("nub"));
            valid(Arrays.equals(n.compile(program),raw),"Source and bytecode disagree");
            h.hint("Compiled nu_ tool  ·  "+raw.length+" bytes");h.gap(15);
            TextView results=h.result("Running…");
            h.work(()->show(n.run(raw)),results::setText,results::setText);
            h.gap(16);h.pair("Edit",()->load(title,program),"Inputs",()->{
                load(title,program);inputs();
            });
            h.gap(14);h.add(h.pill("Export .nub",false,()->h.export(title+".nub",raw)));
        }catch(Exception e){h.hint("This saved tool could not be verified.");}
        h.gap(21);h.add(h.pill("Remove tool",false,()->h.ask("Remove "+title+"?","This removes the private copy and its source.","Remove",()->{
            new AtomicFile(file(title)).delete();tools();
        })));
    }
    void examples(){
        init();h.screen("examples",this::open);h.heading("Examples");
        h.hint("Run an example or change it in the editor. OS examples only print previews.");
        for(String key:new String[]{"programs","policies"}){
            h.section(key.equals("programs")?"Studio":"OS programs");
            JSONArray list=examples.optJSONArray(key);
            for(int i=0;i<list.length();i++){
                JSONObject data=list.optJSONObject(i);
                String title=data.optString("name"),code=data.optString("source");
                h.option("Studio",title,null,()->load(title,code));
            }
        }
    }
    void catalog(){symbols(false);}
    void symbols(boolean insert){
        init();
        int at=source==null?draft.length():Math.max(0,source.getSelectionStart());
        h.screen("symbols",insert?this::editor:this::open);h.heading(insert?"Insert symbol":"84 symbols");
        EditText find=h.field(catalogSearch,"Search symbols or operations",false,64);h.add(find);h.gap(12);
        LinearLayout list=h.col();h.add(list);
        Runnable refresh=()->{
            list.removeAllViews();
            JSONArray data=examples.optJSONArray("symbols");
            String q=Library.lower(catalogSearch);
            int number=0;
            for(int i=0;i<data.length();i++){
                JSONObject s=data.optJSONObject(i);
                String title=s.optString("name"),name=s.optString("canonical");
                int id=s.optInt("id");boolean geo=s.optBoolean("geometry");
                if(!Library.lower(title+" "+name+" "+s.optString("codepoint")+" "+id).contains(q))continue;
                if(i==0||i==59){
                    TextView tag=h.tag(geo?"Geometric forms":"Instructions");
                    h.pad(tag,0,12,0,9);h.add(list,tag);
                }
                number++;
                String symbol=String.valueOf((char)(0xe000+id));
                LinearLayout row=h.row();
                TextView mark=h.label(symbol,32,h.accent,false);mark.setTypeface(geo?geometry:symbols);
                mark.setGravity(CENTER);row.addView(mark,h.lp(52,62));h.space(row,9);
                LinearLayout body=h.col();h.add(body,h.label(title,16,h.fg,true));h.space(body,3);
                h.add(body,h.label(s.optString("codepoint")+(geo?"  ·  "+name:""),12,h.sub,false));h.grow(row,body);
                row.addView(h.glyph(insert?"Plus":"Next",18,h.accent),h.lp(26,42));
                h.button(row,title,Color.TRANSPARENT,16,0,()->{
                    if(!insert){load(title,s.optString("source"));return;}
                    String token=glyph?symbol:(id==1?"push":name);
                    int pos=Math.min(draft.length(),at);
                    String left=draft.substring(0,pos),right=draft.substring(pos);
                    if(!left.isEmpty()&&!left.endsWith("\n"))left+="\n";
                    String addition=token+(Nu.arg(Nu.opcode(id))?" ":"\n");
                    if(!right.isEmpty()&&!right.startsWith("\n")&&!addition.endsWith("\n"))right="\n"+right;
                    if(left.length()+addition.length()+right.length()>64000){h.note("Program too long");return;}
                    draft=left+addition+right;last="";compiled=null;editor();
                    source.setSelection(left.length()+addition.length());h.keyboard(source);
                });
                h.add(list,row);h.rule(list);
            }
            if(number==0)h.add(list,h.label("No matching symbol",15,h.sub,false));
        };
        h.edits(find,s->{catalogSearch=s;refresh.run();});refresh.run();
    }
}
