// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.os.*;
import android.provider.Settings;
import android.text.format.DateFormat;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.util.*;
import java.io.*;
import java.util.concurrent.*;
import static android.view.Gravity.*;

final class Auku {
    final Home h;
    String draft="",question="",reply="",state="",history="";
    LocalBrain active;
    EditText composer;
    TextView output,status;
    View send;
    final Discovery web;
    final News news;
    final Peers peers;
    final Routines routines;
    final Music music;
    final VoicePad voice;
    final Desk desk;
    final Coder coder;
    final Profile profile;
    final Machine assistant;
    final ExecutorService quick=Executors.newSingleThreadExecutor();
    final Future<Command.Grammar> grammar;
    Machine answerPolicy,nicknames;
    boolean spoken;
    int requestId;
    Auku(Home h){
        this.h=h;web=new Discovery(h,this);voice=new VoicePad(this);music=new Music(this);desk=new Desk(this);coder=new Coder(this);profile=new Profile(this);
        assistant=packageProgram("auku_");
        news=new News(this);peers=new Peers(this);routines=new Routines(this);
        grammar=quick.submit(()->{
            Nu compiler=new Nu(h.getAssets().open("tokens.txt"));
            answerPolicy=packageProgram("Answer");
            nicknames=packageProgram("Spoken");
            Command.Grammar g=new Command.Grammar(compiler,program("Route"));
            profile.warm();routines.warm();return g;
        });
    }
    String program(String name)throws IOException{return Home.read(h.getAssets().open("auku/"+name+".nu"),65536);}
    Machine packageProgram(String name){
        try(InputStream in=h.getAssets().open("auku/"+name+".nub");ByteArrayOutputStream data=new ByteArrayOutputStream()){
            byte[] buf=new byte[4096];int n;
            while((n=in.read(buf))!=-1){if(data.size()+n>1048576)throw new IOException();data.write(buf,0,n);}
            return new Machine(data.toByteArray());
        }catch(IOException ex){throw new IllegalStateException("The nu_ program is missing. Update nu_ Home.");}
    }
    synchronized List<Object> decision(Object... fields){
        return new ArrayList<>(assistant.event(fields));
    }
    String copy(String name){return (String)decision(6,name).get(0);}
    void open(boolean focus){
        h.screen("auku",h::home);
        h.heading("auku_","Plus","New conversation",this::clear);
        web.tabs(false);routines.resumeButton();
        voice.prepare();desk.warm();
        if(question.isEmpty()){
            TextView big=h.label("How can I help?",29,h.fg,true);
            big.setLetterSpacing(-.026f);h.add(big);h.gap(9);
            h.hint(copy("intro"));h.gap(16);
            LinearLayout speak=h.row();speak.setGravity(CENTER);speak.setMinimumHeight(h.dp(56));
            speak.addView(h.glyph("Mic",22,h.bg),h.lp(26,26));h.space(speak,9);
            speak.addView(h.label("Speak to auku_",17,h.bg,true));
            h.button(speak,"Speak to auku_",h.accent,30,0,()->voice.begin(false,false));h.add(speak);
            h.gap(13);tools();
            h.gap(11);LinearLayout options=h.row();
            TextView voiceSettings=h.pill("Voice & search",false,this::preferences);
            TextView learning=h.pill("Learning & code",false,profile::show);
            h.pad(voiceSettings,5,8);h.pad(learning,5,8);voiceSettings.setTextSize(14);learning.setTextSize(14);
            h.grow(options,voiceSettings);h.space(options,9);h.grow(options,learning);h.add(options);
            if(h.height()>=800){
                h.gap(12);LinearLayout links=h.row();
                h.grow(links,h.pill("Apps",false,()->h.library.open(false,"")));h.space(links,8);
                h.grow(links,h.pill("Games",false,()->h.library.open(true,"")));h.space(links,8);
                h.grow(links,h.pill("Studio",false,h.studio::open));h.add(links);
            }
        }else{
            for(int i=0;i+1<h.history.size();i+=2){
                h.add(h.label(h.history.get(i),15,h.sub,true));h.gap(8);
                h.add(h.label(h.history.get(i+1),15,h.sub,false));h.gap(13);h.rule(h.body);h.gap(14);
            }
            TextView you=h.label(question,16,h.fg,false);h.pad(you,17,14);
            you.setBackground(h.shape(h.panel,20,h.line));h.add(you);h.gap(21);
            LinearLayout mark=h.row();mark.addView(h.glyph("auku_",23,h.accent),h.lp(25,27));h.space(mark,8);
            h.grow(mark,h.label("auku_",17,h.accent,true));h.add(mark);h.gap(10);
            output=h.label(reply,17,h.fg,false);output.setLineSpacing(h.dp(5),1.01f);
            output.setTextIsSelectable(true);h.add(output);h.gap(13);
            status=h.label(state,13,h.sub,false);
            status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            h.add(status);
            h.gap(12);readRow=h.col();h.add(readRow);readOption();
        }
        LinearLayout.LayoutParams stretch=h.lp(1,20);stretch.weight=1;
        h.body.addView(new Space(h),stretch);
        LinearLayout input=h.row();
        composer=h.field(draft,"Ask auku_",false,1100);
        composer.setImeOptions(EditorInfo.IME_ACTION_SEND|EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING|EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        composer.setOnEditorActionListener((v,a,e)->{
            if(active==null&&(a==EditorInfo.IME_ACTION_SEND||a==EditorInfo.IME_ACTION_DONE||(e!=null&&e.getKeyCode()==KeyEvent.KEYCODE_ENTER&&e.getAction()==KeyEvent.ACTION_UP)))submit(draft);
            return true;
        });
        h.edits(composer,s->draft=s);h.grow(input,composer);h.space(input,9);
        View mic=h.icon("Mic","Use microphone",()->voice.begin(false,false));
        input.addView(mic,h.lp(52,52));h.space(input,7);
        send=sendButton(false);input.addView(send,h.lp(52,52));h.add(input);h.gap(10);
        TextView foot=h.label(online()?"Quick web answers on  ·  Check sources":"Local chat  ·  auku_ can make mistakes",12,h.sub,false);
        foot.setGravity(Gravity.CENTER);h.add(foot);
        if(focus)h.keyboard(composer);
        if(!question.isEmpty())h.bottom();
    }
    LinearLayout readRow;
    void readOption(){
        if(readRow==null)return;
        readRow.removeAllViews();
        if(!reply.isEmpty()){
            TextView t=h.pill("Read aloud",false,()->voice.toggle(reply,""));
            t.setContentDescription("Read aloud or stop");h.add(readRow,t);
            profile.footer(readRow);
        }
    }
    View sendButton(boolean busy){
        View action=h.glyph(busy?"Stop":"Up",23,h.bg);
        h.button(action,busy?"Stop":"Send",h.accent,28,0,()->{if(active!=null)stop(true);else submit(draft);});
        return action;
    }
    void busy(boolean busy){
        if(send==null||!(send.getParent() instanceof LinearLayout))return;
        LinearLayout l=(LinearLayout)send.getParent();
        l.removeView(send);send=sendButton(busy);l.addView(send,h.lp(52,52));
    }
    void clear(){
        stop(true);profile.clear();web.reset();news.clear();peers.clear();routines.clear();desk.clear();music.title="";spoken=false;
        draft=question=reply=state=history="";h.history.clear();open(false);
    }
    void stop(boolean show){
        requestId++;voice.pause();coder.stop();desk.stop();web.stop(show);news.stop();peers.stop();routines.stopWriting();
        if(active!=null){
            active.cancel();active=null;state="Stopped";
            if(show||"auku".equals(h.page)){status.setText(state);busy(false);}
        }
    }
    void choice(LinearLayout row,String glyph,String name,Runnable go){
        LinearLayout l=h.col();h.pad(l,14,9);l.setMinimumHeight(h.dp(72));
        l.addView(h.glyph(glyph,24,h.accent),h.lp(29,30));h.space(l,8);
        h.add(l,h.label(name,16,h.fg,true));h.button(l,name,h.panel,19,h.line,go);h.grow(row,l);
    }
    void tools(){
        List<Object> tools=decision(2);
        LinearLayout row=null;
        for(int i=0;i<tools.size();i+=3){
            final String command=(String)tools.get(i);
            if(i%6==0){if(i>0)h.gap(9);row=h.row();h.add(row);}
            else h.space(row,10);
            choice(row,(String)tools.get(i+1),(String)tools.get(i+2),()->buttonAction(command));
        }
    }
    void devices(){
        h.screen("devices",()->open(false));h.heading("Connect devices");
        h.body.addView(h.glyph("Bluetooth",48,h.accent),h.lp(56,58));h.gap(12);
        h.add(h.label("Choose a connection",26,h.fg,true));h.gap(10);
        h.hint("Pick a trusted device in Android. Confirm the name and pairing code before connecting.");h.gap(18);
        h.option("Bluetooth","Bluetooth","Headphones, speakers or car",()->connect("bluetooth"));
        h.option("Globe","Wi-Fi","Available networks",()->connect("wifi"));
        h.option("External","Cast","TV or wireless display",()->connect("cast"));
        h.option("Speak","Sound & output","Android audio settings",()->h.settings(Settings.ACTION_SOUND_SETTINGS));
        h.gap(19);h.add(h.pill("Music controls",false,music::show));
    }
    static String panel(String which){
        switch(which){
            case "bluetooth":return Settings.ACTION_BLUETOOTH_SETTINGS;
            case "cast":return Settings.ACTION_CAST_SETTINGS;
            case "wifi":return Build.VERSION.SDK_INT>=29?Settings.Panel.ACTION_INTERNET_CONNECTIVITY:Settings.ACTION_WIFI_SETTINGS;
            default:return Settings.ACTION_SETTINGS;
        }
    }
    void connect(String which){
        if(!h.start(new Intent(panel(which)))){
            if(which.equals("wifi"))h.settings(Settings.ACTION_WIFI_SETTINGS);
            else{devices();h.note("Android does not offer that panel here.");}
        }
    }
    boolean online(){return h.prefs.getBoolean("quick.web",false);}
    void online(boolean allow){
        h.prefs.edit().putBoolean("quick.web",allow).apply();
    }
    void preferences(){
        h.screen("voice",()->open(false));h.heading("Voice & search");
        h.hint("Hold Ask auku_ on Home. Release to send or slide up to cancel. In auku_, tap the microphone and pause when done.");
        int method=h.prefs.getInt("voice.provider",0);
        h.section("Listening");
        h.hint("auku_ English works offline. Other languages use a compatible Android speech service.");h.gap(7);
        h.option("Mic","Speech recognition",method==3?"auku_ English · Offline":method==1?"Android on device":method==2?"System service · May use internet":"Choose before first use",voice::setup);
        String tag=h.prefs.getString("voice.locale",Locale.getDefault().toLanguageTag());
        if(method!=3)h.option("Translate","Speech language",Locale.forLanguageTag(tag).getDisplayName(),()->desk.chooseLocale(tag,locale->{
            h.prefs.edit().putString("voice.locale",locale).apply();preferences();
        }));
        boolean yes=h.prefs.getBoolean("voice.reply",true);
        h.option("Speak","Read voice replies",yes?"On · Installed voices only":"Off",()->{
            h.prefs.edit().putBoolean("voice.reply",!yes).apply();preferences();
        });
        h.option("Settings","App permissions","Manage microphone access",()->h.start(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
            android.net.Uri.parse("package:"+h.getPackageName()))));
        h.hint("Voice shortcuts include “open Volt”, “open Paradise Globe”, “open music studio” and “open Mono”. auku_ asks you to confirm similar names.");h.gap(10);
        h.section("Knowledge");
        h.option("Globe","Quick web answers",online()?"On · General questions can search":"Off · Ask me before searching",()->{
            if(online()){online(false);preferences();return;}
            h.ask("Use quick web answers?","auku_ will send short general questions and search requests to your selected search services. They see the query and your IP address. Keep personal details out. Local chat, books and translation stay separate.","Enable",()->{online(true);preferences();});
        });
        h.option("Search","Search providers",WebSearch.LABELS[web.scope],()->{web.show(false);web.sources();});
        h.gap(18);h.hint("Voice input uses the language and models your speech provider supports. Device pairing takes place in Android. Song requests go to a music app.");
        h.section("More actions");
        h.option("Learn","Learning and code","Feedback, source and recent steps",profile::show);
        h.option("Games","Games",null,()->h.library.open(true,""));
        h.option("Learn","Train a classifier",null,h.studio::trainer);
        h.option("Symbols","Browse nu_ symbols",null,h.studio::catalog);
        h.option("auku_","What can auku_ do?",null,()->{open(false);submit("Help");});
    }
    void heard(String value,boolean onWeb,boolean low){
        String q=value.trim();
        if(q.isEmpty()){h.note("Try speaking again.");return;}
        boolean review="review".equals(decision(3,onWeb?1:0,q.length(),low?1:0).get(0));
        if(onWeb){
            web.draft=q.substring(0,Math.min(q.length(),600));web.show(false);
            if(!review)web.send(true,true);else h.note("Check the words, then tap Search.");
        }else{
            draft=q.substring(0,Math.min(q.length(),1100));open(false);
            if(review){h.note("Check the words, then tap Send.");return;}
            if(grammar.isDone()&&q.length()<=96&&nicknames!=null){
                try{
                    List<Object> decision=nicknames.event(Command.plain(q));
                    int mode=((Long)decision.get(0)).intValue();
                    String replacement=(String)decision.get(1);
                    if(mode==2){
                        int turn=h.generation;
                        h.ask("Did you mean “"+replacement+"”?","I heard “"+q+"”. You can also cancel and edit the words.","Yes",()->{
                            if(turn==h.generation&&voice.unlocked()&&"auku".equals(h.page))submit(replacement,true);
                        });
                        return;
                    }
                    if(mode==1){submit(replacement,true);return;}
                }catch(RuntimeException unavailable){h.note("Check the words, then tap Send.");return;}
            }
            submit(q,true);
        }
    }
    void submit(String prompt){submit(prompt,false);}
    void submit(String prompt,boolean fromVoice){
        String q=prompt.trim();
        if(q.isEmpty()){h.keyboard(composer);return;}
        if(active!=null||!"auku".equals(h.page)||q.length()>1100)return;
        voice.pause();h.hide();draft="";composer.setText("");spoken=fromVoice;
        final int request=++requestId;
        if(!grammar.isDone()){
            quick.execute(()->h.main.post(()->{
                if(request==requestId&&!h.isDestroyed()&&!h.paused)submit(q,fromVoice);
            }));
            return;
        }
        Command c;
        try{c=grammar.get().parse(q);}
        catch(Exception e){local(q,"The command program is unavailable. Reinstall the full Home build.");return;}
        // Only a direct typed or spoken request can enter this bridge.
        // Never feed generated replies, documents or web excerpts into submit.
        String command=(String)decision(0,c.phrase.length()>384?"":c.phrase,c.action).get(0);
        if(routines.route(q,fromVoice))return;
        int section=news.classify(c.phrase);
        if("news".equals(command)||section>=0){
            profile.begin("news",fromVoice);news.ask(c.phrase,Math.max(0,section),fromVoice);return;
        }
        profile.begin(command,fromVoice);
        if(command.equals("chat")||command.equals("knowledge")){
            String supplied=profile.prepare(q);
            if(!supplied.isEmpty()){
                local(q,supplied);return;
            }
        }
        if(!act(command,q,c,fromVoice))local(q,"This auku_ action is unavailable.");
    }
    void buttonAction(String name){
        if(!act(name,"",new Command(name,"",""),false))h.note("This tool is unavailable.");
    }
    /** Narrow host adapter. Direct actions from the signed nu_ controller only. */
    boolean act(String command,String q,Command c,boolean fromVoice){
        switch(command){
            case "auku":open(false);break;
            case "news":news.open();break;
            case "peers":peers.open();break;
            case "routines":routines.hub();break;
            case "notes":routines.notes();break;
            case "oidar":h.edition(Home.OIDAR);break;
            case "profile":profile.show();break;
            case "trace":profile.process();break;
            case "mono":h.launch(Home.MONO,"Mono Messenger");break;
            case "shamwui":h.edition(Home.SYNTH);break;
            case "original":h.launch(Home.SHAM,"Shamwui");break;
            case "volt":h.edition(Home.VOLT);break;
            case "globe":h.edition(Home.GLOBE);break;
            case "editions":h.editions();break;
            case "preferences":preferences();break;
            case "volume":h.settings(Build.VERSION.SDK_INT>=29?Settings.Panel.ACTION_VOLUME:Settings.ACTION_SOUND_SETTINGS);break;
            case "books":desk.reader();break;
            case "browser":web.show(true);break;
            case "guard":h.launch(Home.GUARD,"nu_ Guard");break;
            case "games":h.library.open(true,"");break;
            case "apps":h.library.open(false,"");break;
            case "pages":h.pages.overview();break;
            case "studio":h.studio.open();break;
            case "symbols":h.studio.catalog();break;
            case "train":h.studio.trainer();break;
            case "appearance":h.appearance();break;
            case "switcher":h.switcher();break;
            case "home":h.home();break;
            case "settings":h.preferences();break;
            case "android":h.settings(Settings.ACTION_SETTINGS);break;
            case "health":h.health();break;
            case "clock":local(q,DateFormat.getLongDateFormat(h).format(new Date())+" · "+DateFormat.getTimeFormat(h).format(new Date()));break;
            case "help":case "decline":local(q,copy(command));break;
            case "open":h.library.direct(c.argument);break;
            case "song":music.song(c.argument);break;
            case "file":music.pick();break;
            case "play":case "resume":case "pause":case "stop":case "next":case "previous":music.command(command);break;
            case "player":music.show();break;
            case "devices":devices();break;
            case "bluetooth":case "cast":case "wifi":connect(command);break;
            case "summary":desk.digestRequest(c.argument);break;
            case "translate":desk.request(c.argument,fromVoice);break;
            case "translate-desk":desk.translate();break;
            case "speak":voice.aloud(reply,"");break;
            case "code":coder.open("write");break;
            case "write-code":case "convert-code":case "explain-code":case "fix-code":coder.request(command,q,c.argument);break;
            case "web":case "knowledge":lookup(q,c,fromVoice);break;
            case "chat":chat(q,fromVoice);break;
            default:return false;
        }
        return true;
    }
    static boolean personal(String s){
        return s.matches("(?isu).*\\b(?:my|mine|our|us|we|you|your|i|me|myself|account|private|address|password|passcode|email|telephone|phone number|social security|patient|medical|medication|card number)\\b.*")
            &&!s.matches("(?isu)^tell me about (?!.*\\b(?:my|our|me|i|you|account|private)\\b).*");
    }
    void lookup(String q,Command c,boolean voiceQuery){
        boolean explicit=c.action.equals("web");
        String query=explicit?c.argument.trim():q.replaceFirst("(?i)^(?:hey )?auku(?:_| underscore)?[, ]+","")
            .replaceFirst("(?i)^(?:(?:can|could|would) you |please )?(?:what is |what’s |what's |who was |who is |tell me about |explain |define )","")
            .replaceFirst("(?i)^(?:a |an )","").replaceFirst("[?!]+$","").trim();
        if(query.isEmpty()){if(explicit)web.show(true);else chat(q,voiceQuery);return;}
        int decision;
        try{
            int ok=WebSearch.policy(h,query,true,true);
            decision=((Long)answerPolicy.event(explicit?2:1,ok==1?1:0,personal(q)?1:0,online()?1:0,query.length()).get(0)).intValue();
        }catch(Exception e){decision=explicit?1:0;}
        profile.step("Answer.nu",decision==1?"Prepared an editable web request.":decision==2?"Sent a query under the current search setting.":decision==3?"Asked before searching.":"Kept the question local.");
        switch(decision){
            case 1:web.prepare(query,false,false);break;
            case 2:web.prepare(query,true,voiceQuery);break;
            case 3:
                int turn=h.generation;
                draft=q;composer.setText(q);composer.setSelection(composer.length());
                new AlertDialog.Builder(h,h.dialogStyle())
                    .setTitle("Look it up with auku_?").setMessage("Search "+WebSearch.label(web.scope)+" for\n\n“"+query+"”\n\nSearch providers can see this query and your IP address. Enable Quick web answers in Voice & search to skip this step.")
                    .setPositiveButton("Search once",(d,i)->{if(turn==h.generation){draft="";web.prepare(query,true,voiceQuery);}})
                    .setNeutralButton("On device",(d,i)->{if(turn==h.generation){draft="";chat(q,voiceQuery);}})
                    .setNegativeButton("Cancel",null).show();break;
            default:chat(q,voiceQuery);
        }
    }
    void chat(String q,boolean voiceQuery){
        archive();question=q;reply="";state="Starting offline assistant";open(false);busy(true);
        profile.markModel();
        final int token=h.generation;
        active=new LocalBrain(h,(answer,statusText,done)->{
            if(h.generation!=token||h.isDestroyed())return;
            boolean bottom=!h.scroll.canScrollVertically(1);
            reply=answer;state=statusText;
            if(!status.getText().toString().equals(state))status.setText(state);
            output.setText(reply);
            if(bottom)h.bottom();
            if(done){
                active=null;profile.finish(!reply.isEmpty());busy(false);readOption();history=LocalBrain.history(q,reply);
                if(voiceQuery&&!reply.isEmpty())voice.respond(reply);
            }
        });
        if(profile.plan!=null)active.guided(profile.plan.prompt,history,q);else active.start(history,q);
    }
    void archive(){
        if(!reply.isEmpty()){
            h.history.add(question);h.history.add(reply);
            while(h.history.size()>8){h.history.remove(0);h.history.remove(0);}
        }
    }
    void local(String query,String answer){
        archive();question=query;reply=answer;state="Local command";history="";open(false);if(spoken)voice.respond(answer);
    }
}
