// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.util.*;
import static art.nu.home.Nu.valid;

/**
 * Data boundary for the local nu_ style model. Feedback values are four
 * numeric weights per topic, independent of chat text and of the language
 * model's files. Personal programs have no Android action interface.
 */
final class Learning {
    static final String[] TOPICS={"General","How-to","Knowledge","Creative","Code"};
    static final String[] STYLE={"Balanced","Short","Steps","Example"};
    static final class Prediction {
        final String topic;
        final double[] probability;
        final int index;
        Prediction(String topic,int id,double[] p){this.topic=topic;index=id;probability=p;}
    }
    static final class Plan {
        final Prediction pick;
        final String guidance,answer,prompt;
        Plan(Prediction choice,String instructions,String reply,String system){
            pick=choice;guidance=instructions;answer=reply;prompt=system;
        }
    }
    final byte[] learner,personal;
    private final Machine mind;
    private final Map<String,Integer> topics=new HashMap<>();
    Learning(Machine plan,String dictionary,byte[] training,byte[] rules){
        mind=plan;learner=training;personal=rules;
        for(String row:dictionary.split("\\r?\\n"))if(row.startsWith("# @topic ")){
            String[] parts=row.split(" +");
            for(int i=3;i<parts.length;i++)topics.put(parts[i],Integer.parseInt(parts[2]));
        }
    }
    String topic(String q){
        Object[] flags={0,0,0,0,0};
        for(String s:Command.plain(q).split("[^\\p{L}\\p{M}\\p{N}_]+")){
            Integer id=topics.get(s);if(id!=null)flags[id]=1;
        }
        String k=(String)mind.event(flags).get(0);
        valid(Arrays.asList(TOPICS).contains(k),"Unknown topic");
        return k;
    }
    static double value(Object x){
        valid(x instanceof Number,"Expected numbers.");
        double n=((Number)x).doubleValue();
        valid(Double.isFinite(n),"Use finite values.");return n;
    }
    static Object[] row(double[] w,int mode,int style){
        valid(w!=null&&w.length==4&&style>=0&&style<=3,"Invalid learning input.");
        for(double v:w)valid(Double.isFinite(v)&&Math.abs(v)<=4,"Invalid weight.");
        return new Object[]{mode,w[0],w[1],w[2],w[3],style};
    }
    Prediction predict(String category,double[] weights){
        List<Object> out=new Machine(learner).event(row(weights,0,0));
        valid(out.size()==5,"Prediction must print a style and four probabilities.");
        double index=value(out.get(0));
        valid(index==Math.floor(index)&&index>=0&&index<=3,"Choose a style from 0 to 3.");
        double[] p=new double[4];double total=0;
        for(int i=0;i<4;i++){p[i]=value(out.get(i+1));valid(p[i]>=0&&p[i]<=1,"A probability is out of range.");total+=p[i];}
        valid(Math.abs(total-1)<.00001,"The probabilities must sum to 1.");
        return new Prediction(category,(int)index,p);
    }
    double[] train(double[] weights,int choice,boolean positive){
        List<Object> out=new Machine(learner).event(row(weights,positive?1:2,choice));
        valid(out.size()==4,"Training must print four weights.");
        double[] result=new double[4];
        for(int i=0;i<4;i++){
            result[i]=value(out.get(i));
            valid(Math.abs(result[i])<=4,"Keep weights between −4 and 4.");
        }
        return result;
    }
    static String safe(Object x,int max){
        valid(x instanceof String&&((String)x).length()<=max,"The personal program must print two short strings.");
        String v=(String)x;
        valid(!v.contains("<|")&&!v.contains("|>")&&!v.contains("<think>")&&!v.contains("</think>"),"Model control tokens are unavailable.");
        return v;
    }
    Plan plan(String user,double[] weights){
        String key=key(user);
        String category=topic(user);
        Prediction prediction=predict(category,weights);
        String style=(String)mind.event(1,prediction.index).get(0);
        List<Object> out=new Machine(personal).event(key==null?"":key,category,prediction.index,style);
        valid(out.size()==2,"Print guidance first and a local answer second.");
        String guidance=safe(out.get(0),450),reply=safe(out.get(1),2000);
        String prompt=safe(mind.event(2,guidance).get(0),1024);
        return new Plan(prediction,guidance,reply,prompt);
    }
    static String key(String question){
        String k=Command.plain(question);
        return k.isEmpty()||k.length()>700?null:k;
    }
    static byte[] compile(Nu compiler,String source){
        valid(source.length()<=16000,"Use up to 16,000 characters for a personal program.");
        byte[] bytes=compiler.compile(source);
        valid(Arrays.equals(bytes,compiler.compile(compiler.notation(source,true))),"Symbol check failed.");
        // Live answer rules stay finite on the touch thread. Loops and
        // subroutines remain available in the separate full Studio VM.
        String glyphs=compiler.notation(source,true);
        Set<String> seen=new HashSet<>();int count=0;
        for(String row:glyphs.split("\\r?\\n")){
            String line=row.trim();
            if(line.isEmpty()||line.startsWith("#"))continue;
            if(line.matches("[A-Za-z_]\\w*:")){seen.add(line.substring(0,line.length()-1));continue;}
            char op=line.charAt(0);
            valid(++count<=768,"Keep live rules to 768 instructions.");
            valid(op!=0xe00e&&op!=0xe00f,"Use Studio to run subroutines.");
            if(op==0xe00c||op==0xe00d)valid(!seen.contains(line.substring(1).trim()),"Use Studio to run loops.");
        }
        return bytes;
    }
    int validate(){
        int checks=0;
        for(double[] start:new double[][]{new double[4],{1,-2,.1,.4},{-4,4,0,1}}){
            predict("General",start);checks++;
            for(int i=0;i<4;i++)for(int yes=0;yes<2;yes++){
                double[] updated=train(start,i,yes==1);
                predict("General",updated);checks+=2;
            }
        }
        for(String request:new String[]{"Hello","Why is the sky blue?","How do you learn?","Write a song","Explain a function"})
            {plan(request,new double[4]);checks++;}
        return checks;
    }
}
