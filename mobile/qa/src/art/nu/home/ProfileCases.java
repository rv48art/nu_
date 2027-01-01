// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.view.*;
import android.os.*;
import android.widget.*;
import java.util.*;

final class ProfileCases {
    final Smoke t;
    final Home h;
    final Auku a;
    final Profile p;
    final boolean film;
    long start;
    ProfileCases(Smoke s){t=s;h=s.h;a=h.auku;p=a.profile;film="learntour".equals(t.suite);}
    void shot(String label)throws Exception{
        if(t.privateUi)return;
        if(film){
            t.waitForIdleSync();
            t.say("Cue "+(SystemClock.elapsedRealtime()-start)+" "+label);
            SystemClock.sleep(3000);
        }else t.snap(label);
    }
    void submit(String q){
        t.ui(()->{a.clear();a.submit(q);});t.waitForIdleSync();
    }
    void edit(String name,String value){
        t.ui(()->{
            EditText field=(EditText)t.find(h.root,name);
            t.require(field!=null,"Missing input "+name);field.setText(value);field.setSelection(0);
        });
    }
    void run()throws Exception{
        t.until(()->a.grammar.isDone(),25,"auku_ ready");
        if(t.privateUi){
            Learning l=p.engine();t.require(l.validate()==56,"Learning program test");
            t.require(l.predict("General",l.train(new double[4],2,true)).index==2,"Learning model");
            t.require(t.is(()->a.decision(2).size()==30),"Tools in nu_");
            t.say("PASS  Local prediction and feedback calculations without changing personal settings.");
            return;
        }
        if(!Build.HARDWARE.startsWith("ranchu")&&!Build.HARDWARE.startsWith("goldfish"))throw new AssertionError("AVD only");
        if(!p.data.getAll().isEmpty())throw new AssertionError("Use a fresh lab profile to preserve custom learning.");
        start=SystemClock.elapsedRealtime();
        final String q="How do you learn?";
        final String alternate="Welcome to the music room.";
        try{
            submit(q);t.checkPage("auku");
            t.require(t.is(()->a.active==null&&a.reply.startsWith("I learn")&&p.events.size()>=5),"Exact nu_ text answer");
            shot("HowAukuLearns");
            t.ui(p::process);t.checkPage("process");shot("AukuProcess");
            t.tap("View Personal.nu");t.checkPage("program");shot("ProgramSource");
            t.tap("Edit Personal.nu");t.checkPage("profileEdit");shot("RuleEditor");
            String original=p.editSource;
            String revised=original.replaceFirst("I learn your preferred[^\"\\n]*",alternate);
            edit("Local nu_ program",revised);t.tap("Test draft");
            t.until(()->p.verified.equals(revised),16,"Activate tested edit");
            t.require(p.editInfo.endsWith(alternate)&&p.own("Personal")==null,"No edit before Apply");
            shot("RuleTest");t.tap("Apply");t.until(()->"program".equals(h.page),12,"Apply answer");
            p.current=null;
            submit(q);t.require(t.is(()->a.reply.equals(alternate)),"Changed response after reread");shot("CustomAnswer");
            t.ui(()->p.edit("Personal",p::show));
            edit("Local nu_ program","cannot_compile\nhalt\n");t.tap("Test draft");
            t.until(()->t.find(h.root,"Apply")!=null&&!t.find(h.root,"Apply").isEnabled(),10,"Disabled apply");
            t.require(p.own("Personal").equals(revised),"Bad edit did not replace answer");
            t.ui(()->p.install(original,false));t.until(()->p.own("Personal")==null,10,"Undo rules");
            submit(q);t.require(t.is(()->a.reply.startsWith("I learn")),"Restored original");
            t.ui(p::show);t.checkPage("learning");shot("Learning");
            t.tap("Edit my rules");t.checkPage("profileEdit");t.tap("Symbols");t.tap("Test draft");
            t.until(()->!p.verified.isEmpty()&&p.glyph,10,"Test personalised symbols");shot("RuleSymbols");
            t.ui(()->p.edit("Learn",p::show));t.tap("Test draft");
            t.until(()->p.editInfo.contains("Steps after"),10,"Training test");shot("LearningCode");
            t.ui(()->p.teach("What is my rehearsal time?","Tuesday at six",p::answers));
            t.tap("Save answer");t.checkPage("answers");t.require(p.learned().size()==1,"Saved answer");
            submit("what is my rehearsal time");t.require(t.is(()->a.reply.equals("Tuesday at six")&&a.active==null&&a.web.search==null),"Saved answer before web");
            p.data.edit().remove("answer.what is my rehearsal time").apply();
            t.ui(()->p.teach("Hello there","open my camera",p::answers));t.tap("Save answer");submit("Hello there");
            t.require(t.is(()->a.reply.equals("open my camera")&&h.page.equals("auku")),"An answer cannot run an action");
            p.data.edit().remove("answer.hello there").apply();
            submit("Give one quick tip for organizing a desk.");
            t.until(()->a.active==null&&!a.reply.isEmpty(),180,"Generate a local response");
            t.require(t.is(()->p.canVote&&!p.voted&&p.plan!=null),"Model rating");
            shot("ModelFeedback");String topic=p.plan.pick.topic;
            t.ui(()->p.rate(2,true));
            t.require(p.total()==1&&p.engine().predict(topic,p.weights(topic)).index==2,"Updated local weights");
            t.ui(()->p.rate(3,true));t.require(p.total()==1,"One vote per turn");
            t.ui(p::model);shot("LearnedStyle");
            submit("Give another tip for organizing a desk.");
            t.until(()->a.active==null&&!a.reply.isEmpty(),180,"Adaptive answer");
            t.require(p.plan.pick.index==2&&p.plan.guidance.contains("numbered"),"Applied local model preference");
            shot("AdaptedAnswer");
            t.ui(p::show);t.ui(p::model);t.tap("Undo last rating");t.require(p.total()==0,"Rating rollback");
            t.ui(p::model);shot("OriginalWeights");
            t.ui(p::show);t.ui(p::programs);shot("SourceLibrary");
            for(String key:Profile.PROGRAMS){
                String plain=a.program(key);byte[] bytes=h.studio.n.compile(plain);
                t.require(Arrays.equals(bytes,NuSceneRead.read(h.getAssets().open("auku/"+key+".nub"))),"SDK bytecode match "+key);
                String symbols=Home.read(h.getAssets().open("auku/"+key+".nus"),140000);
                t.require(Arrays.equals(bytes,h.studio.n.compile(symbols)),"Symbol parity "+key);
            }
            t.ui(a::clear);t.require(p.events.isEmpty(),"Clear trace");
            t.say("PASS  Live edits, validation, undo, feedback, style reuse, exact answers and signed nu_ programs.");
        }finally{
            t.ui(()->{p.data.edit().clear().commit();p.current=null;p.clear();});
        }
    }
    static final class NuSceneRead {
        static byte[] read(java.io.InputStream stream)throws java.io.IOException{
            try(java.io.InputStream in=stream;java.io.ByteArrayOutputStream data=new java.io.ByteArrayOutputStream()){
                byte[] buf=new byte[4096];int n;
                while((n=in.read(buf))!=-1)data.write(buf,0,n);
                return data.toByteArray();
            }
        }
    }
}
