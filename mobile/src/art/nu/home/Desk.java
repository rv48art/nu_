// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.util.function.Consumer;
import java.io.*;

/** Reading and translation have their own drafts, separate from chat and web. */
final class Desk {
    static final int PICK=166;
    final Auku owner;
    final Home h;
    volatile Phrasebook phrases;
    java.util.concurrent.CompletableFuture<Boolean> loading;
    boolean preparing;
    int serial;
    void warm(){
        if(loading!=null)return;
        loading=java.util.concurrent.CompletableFuture.supplyAsync(()->{
            try{
                Languages.table();
                phrases=new Phrasebook(new Nu(h.getAssets().open("tokens.txt")),owner.program("Phrasebook"));
                return true;
            }catch(Exception e){return false;}
        },h.executor);
    }
    BookJob reading;
    LocalBrain writer;
    Runnable timeout;
    String paste="",topic="",original="",destination="",translation="",resultState="",abstractText="",abstractStatus="";
    Digests.Book book;
    boolean imported;
    int amount=5;
    List<Digests.Pick> excerpts=Collections.emptyList();
    TextView note,out,action;
    EditText source,target;
    Desk(Auku a){owner=a;h=a.h;}
    void stop(){
        serial++;preparing=false;
        if(timeout!=null){h.main.removeCallbacks(timeout);timeout=null;}
        if(reading!=null){reading.cancel();reading=null;}
        if(writer!=null){
            writer.cancel();writer=null;
            if(h.page.equals("translate")){
                resultState="Stopped";if(note!=null)note.setText(resultState);
                if(action!=null)action.setText("Translate");
            }else if(h.page.equals("digest")){
                abstractStatus="Stopped";if(note!=null)note.setText(abstractStatus);
                if(action!=null)action.setText("Write overview");
            }
        }
    }
    void destroy(){clear();}
    void clear(){
        stop();clearBook();
        original=destination=translation=resultState="";
        source=target=null;out=note=action=null;
    }
    void clearBook(){book=null;paste=topic=abstractText=abstractStatus="";imported=false;excerpts=Collections.emptyList();}
    void digestRequest(String arg){
        String s=arg.trim().replaceFirst("^[:：,]+\\s*","");
        if(s.isEmpty()||Command.plain(s).matches("(?:(?:the|a|this|my|a short) )?(?:book|text|document|article|epub|pdf|file|books)")){
            reader();return;
        }
        clearBook();paste=s;reader();
        if(s.length()>=65)summarize();
    }
    void reader(){
        h.screen("reader",()->owner.open(false));
        h.heading("Summaries","Plus","Clear document",()->{clearBook();reader();});
        h.add(h.label("Text & books",29,h.fg,true));h.gap(8);
        h.hint("Get key passages in reading order. Tap a result to see its context. Your text stays on this phone.");h.gap(17);
        h.add(h.pill(imported?"Choose another document":"Choose a document",false,this::pick));h.gap(8);
        if(book!=null&&imported){
            h.hint(description());h.gap(8);
            h.add(h.pill("Use pasted text",false,()->{clearBook();reader();}));
        }else{
            h.hint("TXT, Markdown, EPUB and text PDFs on Android 15. Up to 32 MB. A cloud file provider may download a selected file.");
            h.gap(14);
            EditText input=h.field(paste,"Or paste a passage",true,64000);
            input.setMinLines(4);input.setMaxLines(8);scrollable(input);
            h.edits(input,s->{paste=s;book=null;});h.add(input);
        }
        h.section("Focus");
        EditText search=h.field(topic,"Optional topic",false,100);
        h.edits(search,s->topic=s);h.add(search);
        h.section("Length");
        LinearLayout row=h.row();final int[] sizes={3,5,10};
        final String[] labels={"Brief","Standard","Detailed"};
        for(int i=0;i<3;i++){
            int n=sizes[i];
            if(i>0)h.space(row,7);
            TextView v=h.pill(labels[i],amount==n,()->{amount=n;reader();});
            v.setTextSize(14);h.pad(v,6,9);h.grow(row,v);
        }
        h.add(row);h.gap(15);
        h.add(h.pill("Summarize on this phone",true,this::summarize));h.gap(12);
        note=h.label("",14,h.sub,false);note.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        h.add(note);
    }
    void scrollable(EditText field){
        field.setOnTouchListener((v,e)->{
            if(v.canScrollVertically(-1)||v.canScrollVertically(1))v.getParent().requestDisallowInterceptTouchEvent(e.getActionMasked()!=MotionEvent.ACTION_UP&&e.getActionMasked()!=MotionEvent.ACTION_CANCEL);
            return false;
        });
    }
    void pick(){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
            .putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"text/plain","text/markdown","text/x-markdown","application/epub+zip","application/pdf","application/octet-stream"})
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try{h.startActivityForResult(i,PICK);}catch(RuntimeException e){h.note("Android file picker unavailable.");}
    }
    void picked(Intent i){
        if(i==null||i.getData()==null||!h.page.equals("reader"))return;
        Uri uri=i.getData();
        if(!"content".equals(uri.getScheme())){h.note("Choose a document from Files.");return;}
        h.screen("import",this::reader);h.heading("Reading");
        h.body.addView(h.glyph("Book",49,h.accent),h.lp(58,64));h.gap(14);
        h.add(h.label("Reading on this phone",25,h.fg,true));h.gap(9);h.hint("Preparing the selected document in an isolated reader.");h.gap(24);
        h.add(h.pill("Cancel",false,this::reader));
        BookJob job=new BookJob(h);reading=job;
        timeout=()->{if(reading==job){reader();info("The document took too long to open. Try a smaller file.");}};
        h.main.postDelayed(timeout,45000);
        h.work(()->job.load(uri),b->{
            reading=null;clearBook();imported=true;book=b;reader();summarize();
        },msg->{reader();info(msg);});
    }
    void info(String s){note.setText(s);h.bottom();}
    String description(){
        if(book==null)return "";
        String count=String.format(Locale.getDefault(),"%,d",book.count);
        return count+" characters"+(imported?" · "+book.sections.size()+" readable sections":"")+
            (book.skipped>0?" · "+book.skipped+" without readable text":"")+
            (book.clipped?" · Partial document, limit reached":"");
    }
    void summarize(){
        if(!h.page.equals("reader"))return;
        h.hide();
        if(!imported){
            if(paste.trim().length()<17){info("Paste a longer passage or choose a book.");return;}
            book=new Digests.Book();book.add("Passage",paste);
        }
        if(book==null||book.count==0){info("No text to summarize.");return;}
        Digests.Book source=book;
        String subject=topic.trim();int length=amount;
        abstractText=abstractStatus="";info("Finding key passages…");
        h.work(()->{
            Nu compiler=new Nu(h.getAssets().open("tokens.txt"));
            Machine rank=new Machine(compiler.compile(owner.program("Digest")));
            return Digests.choose(source,length,subject,rank);
        },result->{
            if(book!=source||!topic.trim().equals(subject)){info("Text changed. Tap Summarize to refresh.");return;}
            excerpts=result;
            if(result.isEmpty()){info(subject.isEmpty()?"No suitable sentences. Check the text or choose another book.":"No matching passages. Try another focus word.");return;}
            digest();
        },msg->info("Try a shorter passage or a different topic."));
    }
    String spokenSummary(){
        StringBuilder text=new StringBuilder();
        for(Digests.Pick p:excerpts)text.append(p.line).append("\n\n");
        return text.toString().trim();
    }
    void digest(){
        h.screen("digest",this::reader);
        h.heading("Key passages","Plus","Clear document",()->{clearBook();reader();});
        h.add(h.label(excerpts.size()+(excerpts.size()==1?" passage":" passages"),30,h.fg,true));h.gap(6);
        h.hint(description());h.gap(9);
        if(!topic.trim().isEmpty()){h.hint("Focus · "+topic);h.gap(9);}
        h.hint("Selected from your text. Open a passage to check what came before and after it.");h.gap(14);
        h.pair("Read aloud",()->owner.voice.toggle(spokenSummary(),""),"Translate",()->{
            original=spokenSummary();translation=resultState="";translate();
        });
        h.section("Overview");
        out=h.label(abstractText,17,h.fg,false);out.setTextIsSelectable(true);out.setLineSpacing(h.dp(5),1);h.add(out);
        note=h.label(abstractStatus.isEmpty()?"Optional short summary based on the selected passages. It can miss details.":abstractStatus,13,h.sub,false);
        note.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);h.gap(5);h.add(note);h.gap(10);
        action=h.pill(abstractText.isEmpty()?"Write overview":"Write again",false,this::overview);h.add(action);
        int n=0;
        for(Digests.Pick p:excerpts){
            h.gap(22);h.rule(h.body);h.gap(16);
            LinearLayout panel=h.col();
            LinearLayout bar=h.row();
            h.grow(bar,h.tag((++n)+"   /   "+p.ref(book)));bar.addView(h.glyph("Next",18,h.sub),h.lp(24,22));h.add(panel,bar);h.space(panel,11);
            TextView excerpt=h.label(p.line,17,h.fg,false);excerpt.setLineSpacing(h.dp(5),1.01f);
            h.add(panel,excerpt);h.pad(panel,5,7);
            h.button(panel,"Context for "+p.line,h.bg,12,0,()->context(p));h.add(panel);
        }
        h.gap(18);h.add(h.pill("Change focus or length",false,this::reader));
    }
    void context(Digests.Pick p){
        h.screen("excerpt",this::digest);h.heading("In context");
        h.add(h.tag(p.ref(book)));h.gap(16);
        String s=p.context(book);
        android.text.SpannableString text=new android.text.SpannableString(s);
        int start=s.indexOf(p.line);
        if(start>=0)text.setSpan(new android.text.style.StyleSpan(android.graphics.Typeface.BOLD),start,start+p.line.length(),0);
        TextView t=h.label(text,18,h.fg,false);t.setLineSpacing(h.dp(6),1);t.setTextIsSelectable(true);h.add(t);h.gap(19);
        owner.voice.readButton(s,"");
    }
    void overview(){
        if(writer!=null){stop();return;}
        final int token=h.generation;
        StringBuilder evidence=new StringBuilder();
        int cap=Math.max(80,1000/excerpts.size());
        for(Digests.Pick p:excerpts)evidence.append(p.line,0,Digests.safe(p.line,Math.min(p.line.length(),cap))).append('\n');
        action.setText("Stop");abstractText="";out.setText("");
        writer=new LocalBrain(h,(s,msg,done)->{
            if(token!=h.generation||h.isDestroyed())return;
            abstractText=s;
            abstractStatus=done&&!s.isEmpty()?"AI overview of selected passages · Check against the text":msg;
            out.setText(s);note.setText(abstractStatus);
            if(done){writer=null;action.setText("Write again");}
        });
        writer.explain(evidence.toString());
    }
    void chooseLocale(String selected,Consumer<String> picked){
        Languages.Table languages=Languages.table();
        int style=h.dialogStyle();
        LinearLayout box=h.col();h.pad(box,13,9);
        EditText search=h.field("","Find a language",false,50);
        h.add(box,search);h.space(box,10);
        ListView list=new ListView(h);list.setVerticalScrollBarEnabled(true);
        ArrayList<String> data=new ArrayList<>(languages.labels.keySet());
        ArrayAdapter<String> rows=new ArrayAdapter<String>(h,android.R.layout.simple_list_item_1,data){
            @Override public View getView(int p,View old,ViewGroup parent){
                String text=getItem(p);
                TextView v=h.label((selected.equals(languages.labels.get(text))?"✓  ":"")+text,15,h.fg,false);
                v.setBackgroundColor(h.bg);v.setMinimumHeight(h.dp(50));h.pad(v,13,10);return v;
            }
        };
        list.setAdapter(rows);box.addView(list,h.lp(Ui.ALL,Math.max(120,Math.min(411,h.height()-310))));
        h.edits(search,s->{
            String query=Languages.key(s);data.clear();
            for(Map.Entry<String,String> p:languages.labels.entrySet())if(Languages.key(p.getKey()+" "+p.getValue()).contains(query))data.add(p.getKey());
            rows.notifyDataSetChanged();list.setSelection(0);
        });
        AlertDialog choices=new AlertDialog.Builder(h,style).setTitle("Choose a language").setView(box).setNegativeButton("Cancel",null).create();
        list.setOnItemClickListener((v,row,index,id)->{String code=languages.labels.get(rows.getItem(index));choices.dismiss();picked.accept(code);});
        choices.show();
    }
    void request(String argument,boolean speak){
        String[] parts=Languages.parse(argument);
        original=parts[0];destination=parts[1];translation=resultState="";
        translate();
        if(!original.isEmpty()&&!destination.isEmpty()&&original.length()<800)render(speak);
        else if(destination.isEmpty())h.keyboard(target);
    }
    void translate(){
        warm();
        h.screen("translate",()->owner.open(false));h.heading("Translate","Plus","Clear translation",()->{original=destination=translation=resultState="";translate();});
        h.add(h.label("Translate a passage",23,h.fg,true));h.gap(7);
        h.hint("auku_ tries to detect the language. Results vary by language, especially with a small offline model.");h.gap(15);
        source=h.field(original,"Text to translate",true,6000);source.setMinLines(3);source.setMaxLines(8);scrollable(source);h.add(source);
        h.section("Translate into");
        LinearLayout row=h.row();target=h.field(destination,"Language name",false,64);h.grow(row,target);h.space(row,9);
        row.addView(h.icon("Globe","Choose a language",()->chooseLocale(Languages.table().tag(destination),tag->{
            target.setText(Languages.name(tag));target.setSelection(target.length());
        })),h.lp(52,52));h.add(row);h.gap(14);
        action=h.pill("Translate on device",true,()->render(false));h.add(action);h.gap(13);
        note=h.label(resultState.isEmpty()?"Type a language name or choose from Android’s list.":resultState,13,h.sub,false);
        note.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);h.add(note);h.gap(11);
        out=h.label(translation,20,h.fg,false);out.setTextIsSelectable(true);out.setLineSpacing(h.dp(5),1);h.add(out);
        h.edits(source,s->{original=s;changed();});
        h.edits(target,s->{destination=s;changed();});
        h.gap(16);
        h.pair("Read aloud",()->{
            String code=Languages.table().tag(destination);
            if(code.isEmpty()){h.note("Select a language from the list for speech.");return;}
            owner.voice.toggle(translation,code);
        },"Use result",()->{
            if(translation.isEmpty()){h.note("Translate a passage first.");return;}
            if(writer!=null)stop();
            original=translation;translation=resultState=destination="";translate();h.keyboard(target);
        });
        h.section("Other translators");
        h.option("External","Android translator","Choose an app to receive this text",()->external(false));
        h.option("Globe","Google Translate","Review before opening a web page",()->external(true));
        h.gap(7);h.hint("External translators have their own language coverage and privacy policies. Do not send sensitive text.");
    }
    void changed(){
        if(writer!=null||preparing)stop();
        translation=resultState="";out.setText("");note.setText("Ready to translate locally.");
    }
    void render(boolean spoken){
        if(writer!=null||preparing){stop();action.setText("Translate on device");note.setText("Stopped");return;}
        String dest=destination.trim(),input=original.trim();
        if(input.isEmpty()){h.keyboard(source);note.setText("Add a phrase first.");return;}
        if(!Languages.TARGET.matcher(dest).matches()){
            h.keyboard(target);note.setText("Type a language name or use the globe.");return;
        }
        if(input.length()>1300){note.setText("For offline translation, split this text into passages under 1,300 characters each.");return;}
        h.hide();translation="";out.setText("");action.setText("Stop");
        if(!loading.isDone()){
            int turn=h.generation,task=++serial;
            preparing=true;note.setText("Preparing local language tools…");
            loading.whenComplete((ok,err)->h.main.post(()->{
                if(!h.isDestroyed()&&turn==h.generation&&serial==task&&preparing){
                    preparing=false;render(spoken);
                }
            }));
            return;
        }
        String code=Languages.table().tag(dest);
        if(phrases!=null){
            String fixed=phrases.translate(input,code);
            if(!fixed.isEmpty()){
                translation=fixed;resultState="nu_ phrasebook · On this phone";
                out.setText(fixed);note.setText(resultState);action.setText("Translate on device");
                if(spoken&&h.prefs.getBoolean("voice.reply",true))owner.voice.aloud(translation,code);
                return;
            }
        }
        String label=code.isEmpty()?dest:Languages.name(code);
        translatePart(Languages.split(input),0,label,code,spoken);
    }
    void translatePart(List<String> parts,int i,String label,String code,boolean spoken){
        String prefix=translation.isEmpty()?"":translation+"\n";
        int token=h.generation;
        writer=new LocalBrain(h,(s,msg,done)->{
            if(token!=h.generation||h.isDestroyed())return;
            translation=prefix+s;out.setText(translation);
            String step=parts.size()==1?"":(i+1)+" of "+parts.size()+" · ";
            resultState=step+msg;note.setText(resultState);
            if(done){
                writer=null;
                if(!s.isEmpty()&&msg.equals("Generated on this phone")){
                    if(i+1<parts.size()){translatePart(parts,i+1,label,code,spoken);return;}
                    resultState="On-device translation · Check unfamiliar phrases";note.setText(resultState);
                    if(spoken&&!code.isEmpty()&&h.prefs.getBoolean("voice.reply",true))owner.voice.aloud(translation,code);
                }
                action.setText("Translate on device");
            }
        });
        writer.render(label,parts.get(i));
    }
    void external(boolean online){
        h.hide();String s=original.trim();
        if(s.isEmpty()){note.setText("Enter the text to translate.");return;}
        if(online&&(s.length()>1000||WebSearch.sensitive(s))){
            note.setText("Use a short public phrase without private details for the web.");return;
        }
        String id=Languages.table().tag(destination);
        if(online&&id.isEmpty()){note.setText("Pick a target using the globe first.");return;}
        h.ask(online?"Open Google Translate?":"Send to another translator?",
            (online?"Google will receive the text and target language in the URL. It may appear in browser history.":"Android will share this text with the translator you choose. Set your target language there. It may use the internet.")+
            "\n\n"+s.substring(0,Digests.safe(s,Math.min(200,s.length())))+(s.length()>200?"… ("+s.length()+" characters)":""),
            "Continue",()->{
                Intent i;
                if(online){
                    String lang=id.startsWith("zh-")?(id.contains("Hant")?"zh-TW":"zh-CN"):Locale.forLanguageTag(id).getLanguage();
                    Uri u=new Uri.Builder().scheme("https").authority("translate.google.com").path("/")
                        .appendQueryParameter("sl","auto").appendQueryParameter("tl",lang)
                        .appendQueryParameter("text",s).appendQueryParameter("op","translate").build();
                    i=new Intent(Intent.ACTION_VIEW,u).addCategory(Intent.CATEGORY_BROWSABLE);
                }else{
                    Intent share=new Intent("android.intent.action.TRANSLATE").putExtra(Intent.EXTRA_TEXT,s);
                    if(share.resolveActivity(h.getPackageManager())==null){h.note("No Android translator is installed.");return;}
                    i=Intent.createChooser(share,"Translate with");
                }
                if(!h.start(i))h.note("Android could not open a translator.");
            });
    }
}
