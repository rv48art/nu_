// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import static art.nu.home.Nu.valid;

/** A single reviewed run, held in memory. No alarms, receivers or workers
 * resume a routine after process death. Only Android Clock owns its alarms.
 */
final class RoutineRun {
    final Routines studio;
    final Home h;
    final List<String> ledger=new ArrayList<>();
    List<PhoneActions.Target> plan=Collections.emptyList();
    String state="",error="",title="";
    int at,turn;
    long start,away;
    boolean authorized,autoClock,waiting,returning,entered,news,awaitPlayer;
    RoutineRun(Routines owner){studio=owner;h=owner.h;}
    boolean active(){return authorized&&!expired();}
    boolean expired(){return (SystemClock.elapsedRealtime()-start)/1000>900;}
    boolean foreground(){return h.auku.voice.unlocked()&&!h.paused&&h.hasWindowFocus()&&!h.isFinishing()&&!h.isDestroyed();}
    boolean here(){return "routineRun".equals(h.page);}
    String gate(PhoneActions.Target target,boolean confirmed){
        return studio.engine().gate(here()&&h.hasWindowFocus()&&!h.paused,h.auku.voice.unlocked(),authorized,
            !authorized,at,plan.size(),target==null?"direct":target.step.action.mode,target==null||target.ready,
            confirmed,(int)((SystemClock.elapsedRealtime()-start)/1000));
    }
    void start(RoutinePlan.Program program,List<PhoneActions.Target> targets,String token){
        if(!"routinePreview".equals(h.page)||!foreground()||active()||program!=studio.program||targets.size()!=program.steps.size()||
            !PhoneActions.hex(program.source).equals(token)||!studio.source.equals(program.source)){
            h.note("Test your latest code before running.");return;
        }
        try{
            RoutinePlan.Program verified=studio.engine().compile(program.source);
            valid(Arrays.equals(verified.code,program.code),"Retest the plan.");
            for(int i=0;i<targets.size();i++)valid(targets.get(i).ready&&verified.steps.get(i).line().equals(targets.get(i).step.line()),"Recheck all steps.");
            cancel(false);ledger.clear();state=error="";title=studio.name.isEmpty()?"This routine":studio.name;
            plan=new ArrayList<>(targets);at=0;authorized=true;start=SystemClock.elapsedRealtime();
            studio.owner.profile.begin("routine",false);
            studio.owner.profile.step("Dry run",plan.size()+" steps checked. Run approved in the foreground.");
            view();queue(160);
        }catch(RuntimeException refused){h.note("Test the plan again.");}
    }
    void cancel(boolean show){
        authorized=waiting=returning=entered=autoClock=news=awaitPlayer=false;turn++;
        plan=Collections.emptyList();ledger.clear();at=0;state=error=title="";
        if(show){h.note("Stopped. Actions already sent to apps stay in effect.");studio.hub();}
    }
    void expire(){
        if(!authorized)return;cancel(false);studio.hub();h.note("Review the routine again after 15 minutes.");
    }
    void detach(){
        // Changing pages can never silently approve or dispatch another action.
        if(!entered&&here()){turn++;autoClock=returning=waiting=false;}
    }
    void pause(){
        if(!authorized)return;
        if(!awaitPlayer&&!autoClock){turn++;waiting=false;}
    }
    void focus(){
        if(!authorized||!here()||!foreground())return;
        if(expired()){expire();return;}
        if(returning||autoClock&&away>0&&SystemClock.elapsedRealtime()-away<10000){
            returning=autoClock=false;away=0;queue(360);
        }else if(!awaitPlayer&&!waiting)view();
    }
    void playerResult(boolean ok){
        if(!authorized||!awaitPlayer)return;
        awaitPlayer=false;waiting=false;
        if(!ok){error="Oidar couldn’t start an exact match. Check the station or title in Oidar.";returning=false;}
        else{done("Oidar started playback");returning=true;}
        if(here()&&foreground()){view();if(returning){returning=false;queue(360);}}
    }
    boolean readingNews(){return active()&&news;}
    void leaveNews(){
        if(!readingNews()){studio.owner.open(false);return;}
        news=false;view();
    }
    void screen(){
        entered=true;
        try{h.screen("routineRun",()->{if(active())stopDialog();else studio.hub();});}
        finally{entered=false;}
    }
    void stopDialog(){
        turn++;waiting=returning=autoClock=false;
        h.ask("Stop this routine?","Steps already sent to Android or another app will stay in effect.","Stop",()->cancel(true));
    }
    void view(){
        if(authorized&&expired()){expire();return;}
        if(!authorized){studio.hub();return;}
        news=false;
        screen();h.heading("auku_","Stop","Stop routine",()->cancel(true));
        boolean end=at>=plan.size();
        String progress=end?"End of routine":"Step "+(at+1)+" of "+plan.size();
        h.add(h.tag(progress));h.gap(8);
        h.add(h.label(title,25,h.fg,true));h.gap(12);
        LinearLayout strip=h.row();
        for(int i=0;i<plan.size();i++){
            if(i!=0)h.space(strip,5);
            View chip=new View(h);chip.setBackground(h.shape(i<at?h.accent:i==at?h.sub:h.line,5,0));
            strip.addView(chip,h.wt(5,1));
        }
        h.add(strip);h.gap(18);
        if(end){
            h.hint("All steps handled. Requests handed to another app can still need review there.");
            h.gap(16);h.add(h.pill("Done",true,()->{cancel(false);studio.hub();}));
        }else{
            final PhoneActions.Target current=plan.get(at);
            h.add(h.label(current.step.title(),21,h.fg,true));h.gap(8);h.hint(current.detail);h.gap(14);
            if(!error.isEmpty())studio.message(error);
            else if(!state.isEmpty())studio.message(state);
            if(awaitPlayer){h.hint("Waiting for Oidar to start…");}
            else if(waiting){h.hint("Checking the next step…");}
            else{
                final int index=at;
                boolean ask=variable(current.step);
                boolean review=current.step.action.mode.matches("handoff|shortcut");
                if(ask){variableInput(current,index);}
                else{
                    if(review){h.hint(reviewNote(current.step));h.gap(13);}
                    TextView next=h.pill(review?"Review and open":error.isEmpty()?"Continue":"Try again",true,()->{
                        if(at==index&&!waiting&&here())next(review,null);
                    });
                    next.setFilterTouchesWhenObscured(true);h.add(next);
                }
                h.gap(9);h.pair("Skip step",()->{
                    if(at!=index||waiting||!here())return;
                    done("Skipped");view();
                },"Stop",()->cancel(true));
            }
        }
        if(!ledger.isEmpty()){
            h.section("This run");
            for(int i=ledger.size()-1;i>=0;i--){
                LinearLayout row=h.row();h.pad(row,1,10);row.addView(h.glyph("Check",20,h.accent),h.lp(26,30));h.space(row,8);
                h.grow(row,h.label(ledger.get(i),15,h.fg,false));h.add(row);h.rule(h.body);
            }
        }
        if(end){authorized=false;turn++;plan=Collections.emptyList();waiting=autoClock=returning=false;}
    }
    static String reviewNote(RoutinePlan.Step step){
        switch(step.action.key){
            case "share":return "The Android chooser will receive this text. Select an app and confirm any sharing yourself.";
            case "email":case "sms":return "The receiving app gets this text as a draft. You choose the recipient and send.";
            case "dial":return "This opens the dial pad. You decide whether to place the call.";
            case "calendar":return "Choose the date and confirm the event in Calendar.";
            case "shortcut":return "This invokes the app’s own shortcut. Check the app and action, as it can take effect immediately.";
            default:return "This sends the text shown above to the selected app. That app may use the internet.";
        }
    }
    static boolean variable(RoutinePlan.Step s){return s.arg.equals("?")&&s.action.key.matches("maps|share|sms|email|search");}
    void variableInput(PhoneActions.Target current,int index){
        String what=current.step.action.key;
        String hint=what.equals("maps")?"Destination":what.equals("search")?"Search words":"Your message";
        EditText text=h.field("",hint,false,what.equals("maps")||what.equals("search")?180:320);h.add(text);h.gap(10);
        h.hint("Only for this run. "+reviewNote(current.step));h.gap(12);
        TextView send=h.pill("Review and open",true,()->{
            if(at!=index||waiting||!here())return;
            String value=text.getText().toString().trim();
            if(value.isEmpty()||"?".equals(value)){h.note("Enter "+hint.toLowerCase(Locale.ROOT)+" first.");return;}
            try{
                RoutinePlan.Step item=studio.engine().validate(what,value,plan.size());
                h.hide();next(true,item);
            }catch(RuntimeException e){h.note("Check the text and try again.");}
        });
        send.setFilterTouchesWhenObscured(true);h.add(send);
    }
    void queue(long delay){
        final int request=++turn;
        h.main.postDelayed(()->{if(request==turn&&authorized&&here()&&foreground()&&!waiting&&!awaitPlayer)next(false,null);},delay);
    }
    void next(boolean confirmed,RoutinePlan.Step filled){
        if(!here()||!authorized||waiting||awaitPlayer)return;
        if(expired()){expire();return;}
        if(at>=plan.size()){view();return;}
        PhoneActions.Target target=plan.get(at);
        String rule=gate(target,confirmed);
        if(rule.equals("stop")){expire();return;}
        if(!rule.equals("dispatch")||variable(target.step)&&filled==null){
            if(rule.equals("review")&&state.isEmpty())state="Review this step before leaving auku_.";
            view();return;
        }
        if(filled!=null&&(!variable(target.step)||!filled.action.key.equals(target.step.action.key)||!confirmed))return;
        int request=++turn;waiting=true;error=state="";view();
        RoutinePlan.Step item=filled==null?target.step:filled;
        h.work(()->studio.apps.resolve(item,item.action.key.equals("open")?h.library.launchers():Collections.emptyList()),verified->{
            if(request!=turn||!authorized)return;
            waiting=false;
            if(!verified.ready||!target.receiver.equals(verified.receiver)||filled==null&&!target.same(verified)){
                error="The receiving app changed. Stop and test the routine again.";view();return;
            }
            if(!"dispatch".equals(gate(verified,confirmed))){if(here())view();return;}
            dispatch(verified);
        },reason->{if(request==turn){waiting=false;error="Couldn’t recheck the selected app.";view();}});
    }
    void done(String message){
        if(at>=plan.size())return;
        String label=plan.get(at).step.action.label;
        ledger.add((at+1)+"  "+label+" · "+message);
        studio.owner.profile.step(label,"Step "+(at+1)+" processed. Private input is excluded from this record.");
        error="";state="";at++;turn++;
    }
    void dispatch(PhoneActions.Target now){
        if(!foreground()||!here()||!authorized||expired())return;
        RoutinePlan.Step step=now.step;
        String key=step.action.key,mode=step.action.mode;
        try{
            if(key.equals("news")){
                done("Opened public headlines");news=true;studio.owner.news.open();return;
            }
            if(key.equals("note")){
                studio.note(step.arg);done("Saved on this phone");view();if(active())queue(650);return;
            }
            if(key.equals("show")||key.equals("time")){
                String text=key.equals("show")?step.arg:java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM,java.text.DateFormat.SHORT).format(new Date());
                done(text);view();if(active())queue(1600);return;
            }
            if(mode.equals("oidar"))awaitPlayer=true;
            if(!studio.apps.dispatch(now)){
                awaitPlayer=false;error="Android couldn’t open this action. Nothing else has been started.";view();return;
            }
            if(awaitPlayer){view();return;}
            if(key.equals("media")){
                done("Control sent to the active player");view();if(active())queue(620);return;
            }
            done(mode.equals("clock")?"Requested from Clock":"Handed to Android");
            boolean clock=mode.equals("clock");
            state=clock?"Check the timer or alarm in Clock.":"Continue when you’re finished in the app.";
            autoClock=clock;away=SystemClock.elapsedRealtime();view();
            if(autoClock&&active()){
                // Some clocks perform the requested action without changing focus.
                int marker=turn;
                h.main.postDelayed(()->{if(marker==turn&&autoClock&&foreground()&&here())focus();},1700);
            }
        }catch(Exception issue){awaitPlayer=false;error="That step didn’t return a result. Check the app before retrying.";view();}
    }
}
