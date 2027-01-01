// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.net.Uri;
import android.text.TextUtils;
import android.text.format.DateFormat;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.util.*;
import static android.view.Gravity.CENTER;

/** A separate draft and a separate thread of results. Nothing from local chat
 * enters a network request. Reopening, rotating and changing sources do not send. */
final class Discovery {
    final Home h;
    final Auku owner;
    int scope;
    String draft="",query="",notice="",summary="",label="";
    WebSearch search;
    WebSearch.Report report;
    LocalBrain writer;
    EditText field;
    LinearLayout input;
    TextView output,status,progress,summaryAction;
    View action;
    Discovery(Home home,Auku a){h=home;owner=a;}
    void tabs(boolean web){tabs(web?1:0);}
    void tabs(int selected){
        LinearLayout row=h.row();row.setBackground(h.shape(h.panel,28,h.line));h.pad(row,4,4);
        String[] names={"On device","Web search","News"};
        for(int i=0;i<names.length;i++){
            int id=i;boolean on=selected==id;
            TextView word=h.label(names[i],h.width()<350?13:14,on?h.bg:h.fg,true);
            word.setGravity(CENTER);word.setMinimumHeight(h.dp(46));
            word.setSelected(on);
            h.button(word,names[i],on?h.accent:h.panel,25,0,()->{
                if(on)return;
                if(id==2)owner.news.open();else if(id==1)show(false);else owner.open(false);
            });
            row.addView(word,h.wt(Ui.AUTO,id==1?1.19f:id==2?.78f:1.04f));
        }
        h.add(row);h.gap(19);
    }
    void reset(){
        stop(false);scope=0;draft=query=notice=summary=label="";report=null;
    }
    void prepare(String text,boolean searchNow,boolean spoken){
        stop(false);draft=text;query=notice=summary=label="";report=null;
        show(text.isEmpty());
        if(searchNow)send(true,spoken);
    }
    void show(boolean focus){
        h.screen("web",()->owner.open(false));
        h.heading("auku_","Plus","New conversation",owner::clear);
        tabs(true);
        if(report==null&&query.isEmpty()){
            h.gap(4);h.body.addView(h.glyph("Globe",41,h.accent),h.lp(48,50));h.gap(10);
            TextView title=h.label("Search the web",31,h.fg,true);
            title.setLetterSpacing(-.03f);h.add(title);h.gap(9);
            h.hint("Find sources and summarize results on this phone.");h.gap(17);
        }
        input=h.row();
        field=h.field(draft,"Search the web",false,600);
        field.setImeOptions(EditorInfo.IME_ACTION_SEARCH|EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING|EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        field.setOnEditorActionListener((v,a,e)->{
            if(search==null&&writer==null&&(a==EditorInfo.IME_ACTION_SEARCH||a==EditorInfo.IME_ACTION_DONE||
                (e!=null&&e.getKeyCode()==KeyEvent.KEYCODE_ENTER&&e.getAction()==KeyEvent.ACTION_UP)))send();
            return true;
        });
        h.edits(field,s->draft=s);h.grow(input,field);h.space(input,9);
        View mic=h.icon("Mic","Speak a web search",()->owner.voice.begin(false,true));
        input.addView(mic,h.lp(52,52));h.space(input,7);
        action=null;icon();
        h.add(input);h.gap(10);
        LinearLayout choice=h.row();
        choice.addView(h.glyph("Settings",17,h.accent),h.lp(25,28));h.space(choice,7);
        h.grow(choice,h.label(WebSearch.LABELS[scope],15,h.fg,true));h.space(choice,9);
        choice.addView(h.glyph("Next",17,h.sub),h.lp(21,26));
        h.pad(choice,5,9);choice.setMinimumHeight(h.dp(48));
        h.button(choice,"Choose sources. "+WebSearch.LABELS[scope],h.bg,14,0,this::sources);h.add(choice);
        h.hint("Search or speak to send your query to "+WebSearch.label(scope)+". Keep private details out.");
        h.gap(16);
        progress=h.label(notice,14,h.sub,false);
        progress.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        progress.setVisibility(notice.isEmpty()?View.GONE:View.VISIBLE);h.add(progress);
        if(report==null){
            if(query.isEmpty()){
                h.section("Try a search");
                example("Linux kernel");example("How solar cells work");example("James Webb Space Telescope");
            }
        }else results();
        if(focus)h.keyboard(field);
    }
    void example(String q){h.option("Search",q,null,()->{field.setText(q);field.setSelection(q.length());h.keyboard(field);});}
    void sources(){
        if(search!=null||writer!=null){h.note("Stop the current search or summary first.");return;}
        String[] list=new String[5];list[0]="All sources";
        for(int i=1;i<list.length;i++)list[i]=WebSearch.LABELS[i]+"  ·  "+WebSearch.SOURCES[i];
        new AlertDialog.Builder(h,h.dialogStyle())
            .setTitle("Where to search").setSingleChoiceItems(list,scope,(d,i)->{
                d.dismiss();
                if(scope!=i){
                    scope=i;report=null;query=notice=summary=label="";show(false);
                }
            }).setNegativeButton("Cancel",null).show();
    }
    void icon(){
        if(action!=null)input.removeView(action);
        boolean active=writer!=null||search!=null;
        action=h.glyph(active?"Stop":"Search",22,h.bg);
        h.button(action,active?"Stop":"Search online",h.accent,28,0,()->{
            if(writer!=null||search!=null)stop(true);else send();
        });input.addView(action,h.lp(52,52));
    }
    void explain(String msg){
        notice=msg;progress.setText(msg);progress.setVisibility(msg.isEmpty()?View.GONE:View.VISIBLE);
    }
    void stop(boolean visible){
        boolean was=search!=null||writer!=null;
        if(search!=null){search.cancel();search=null;notice="Search stopped";}
        if(writer!=null){writer.cancel();writer=null;label="Summary stopped";}
        if(was&&h.page.equals("web")&&!h.isDestroyed()){
            if(progress!=null)explain(notice);
            if(status!=null)status.setText(label);
            if(summaryAction!=null)retry();
            if(input!=null)icon();
        }
    }
    void send(){send(false,false);}
    void send(boolean fast,boolean spoken){
        if(search!=null||writer!=null||!h.page.equals("web"))return;
        String q=draft.trim();
        if(q.isEmpty()){h.keyboard(field);return;}
        try{
            if(WebSearch.policy(h,q,true,"web".equals(h.page))!=1){
                explain("Use up to 300 characters. Remove links, long numbers and private details.");return;
            }
        }catch(Exception e){explain("Web search is unavailable. Use On device to keep chatting.");return;}
        h.hide();query=draft=q;notice="Searching "+WebSearch.LABELS[scope].toLowerCase(Locale.ROOT)+"…";
        report=null;summary=label="";show(false);
        search=new WebSearch();icon();
        int token=h.generation;
        search.start(h,q,scope,fast,answer->{
            if(token!=h.generation||h.isDestroyed())return;
            search=null;report=answer;
            if(answer==null||answer.count==0)notice=answer==null?"Search unavailable. Try again.":answer.failure+"  ·  Try again or choose another source.";
            else if(answer.hits.isEmpty())notice="No results with HTTPS links. Try other words or change sources.";
            else notice="";
            if(fast&&answer!=null&&!answer.hits.isEmpty()){
                summary=answer.quick;
                label=summary.isEmpty()?"No close passages. Check these links or try a shorter question.":"Source excerpts · Check the numbered references";
            }
            show(false);
            if(spoken&&!summary.isEmpty()){
                String first=summary.split("\\n\\n")[0];
                java.util.regex.Matcher m=java.util.regex.Pattern.compile("^\\[([1-6])\\] (.*)").matcher(first);
                if(m.matches()){
                    int i=Integer.parseInt(m.group(1))-1;
                    if(i>=0&&i<answer.hits.size())owner.voice.respond(WebSearch.SOURCES[answer.hits.get(i).source]+" says. "+m.group(2));
                }
            }
        });
    }
    void visit(WebSearch.Hit hit){
        if(!hit.url.equals(WebSearch.link(hit.url))||hit.url.isEmpty())return;
        h.ask("Open "+hit.host+"?","This link will open outside auku_. The destination can see your IP address.\n\n"+hit.url,"Open",()->{
            Intent i=new Intent(Intent.ACTION_VIEW,Uri.parse(hit.url)).addCategory(Intent.CATEGORY_BROWSABLE);
            if(!h.start(i))h.note("No app is available to open web links.");
        });
    }
    void results(){
        if(report.count==0)return;
        String when=DateFormat.getTimeFormat(h).format(new Date(report.at));
        if(!report.offline.isEmpty()){h.gap(10);h.hint("Unavailable · "+TextUtils.join(", ",report.offline));}
        if(report.hits.isEmpty())return;
        h.rule(h.body);h.gap(18);
        h.add(h.tag(report.hits.size()+(report.hits.size()==1?" result":" results")+"   /   "+when));h.gap(8);
        h.add(h.label(query,23,h.fg,true));h.gap(13);
        LinearLayout area=h.col();area.setBackground(h.shape(h.panel,21,h.line));h.pad(area,15,14);
        LinearLayout lead=h.row();lead.addView(h.glyph("auku_",21,h.accent),h.lp(25,26));h.space(lead,8);
        h.grow(lead,h.label("auku_",16,h.accent,true));h.add(area,lead);h.space(area,9);
        output=h.label(summary,16,h.fg,false);output.setLineSpacing(h.dp(5),1f);output.setTextIsSelectable(true);
        output.setVisibility(summary.isEmpty()?View.GONE:View.VISIBLE);h.add(area,output);
        status=h.label(label.isEmpty()?"auku_ can select passages on this phone. The numbers refer to the sources below.":label,13,h.sub,false);
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        h.space(area,6);h.add(area,status);h.space(area,12);
        summaryAction=h.pill(summary.isEmpty()?"Summarize on this phone":"Summarize again",true,()->{
            if(writer==null)summarize();else stop(true);
        });
        h.add(area,summaryAction);h.add(area);h.gap(12);
        if(!summary.isEmpty()){voiceRead();h.gap(12);}
        int n=0;
        for(WebSearch.Hit r:report.hits){
            LinearLayout item=h.col();h.pad(item,2,16);
            LinearLayout row=h.row();
            TextView number=h.mono(String.format(Locale.ROOT,"%02d",++n),12,h.sub);
            row.addView(number,h.lp(27,24));h.grow(row,h.label(WebSearch.SOURCES[r.source]+"  ·  "+r.host,12,h.sub,true));h.space(row,8);
            row.addView(h.glyph("External",16,h.accent),h.lp(20,22));
            h.add(item,row);h.space(item,8);h.add(item,h.label(r.title,17,h.fg,true));
            if(!r.summary.isEmpty()){
                h.space(item,6);TextView text=h.label(r.summary,14,h.sub,false);
                text.setLineSpacing(h.dp(3),1f);h.add(item,text);
            }
            h.button(item,"Source "+n+". "+r.title+". "+r.host+". "+r.summary,h.bg,12,0,()->visit(r));
            h.add(item);h.rule(h.body);
        }
        h.gap(14);h.hint("Results are excerpts or titles. Wikipedia text is from its contributors under CC BY-SA. Links open only when you confirm.");
    }
    void voiceRead(){
        TextView read=h.pill("Read excerpts",false,()->owner.voice.toggle(summary,""));
        h.add(read);
    }
    void summarize(){
        if(writer!=null||search!=null||report==null||report.hits.isEmpty()||!h.page.equals("web"))return;
        int token=h.generation;
        label="Preparing an on-device summary";summary="";
        output.setText("");output.setVisibility(View.VISIBLE);status.setText(label);
        summaryAction.setText("Stop summary");summaryAction.setContentDescription("Stop summary");
        writer=new LocalBrain(h,(s,message,done)->{
            if(token!=h.generation||h.isDestroyed())return;
            if(!done){status.setText(message.startsWith("Writing")?"Selecting passages on this phone":message);return;}
            boolean model=message.equals("Generated on this phone")||message.startsWith("Length limit");
            try{
                summary=report.highlights(h,query,model?s:"");
                label=summary.isEmpty()?"No close passages. Review the links or refine your query.":model?"Source excerpts · Selected on this phone":"Source excerpts · Local AI not available";
            }catch(Exception e){summary="";label="Could not select excerpts. Read the results below.";}
            status.setText(label);output.setText(summary);
            writer=null;icon();retry();
        });
        icon();writer.summarize(query,report.evidence());
    }
    void retry(){
        if(summaryAction==null)return;
        summaryAction.setText(summary.isEmpty()?"Try summary again":"Summarize again");
        summaryAction.setContentDescription(summaryAction.getText());
    }
}
