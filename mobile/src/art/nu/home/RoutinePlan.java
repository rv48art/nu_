// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.util.*;
import java.util.regex.*;
import java.nio.charset.StandardCharsets;
import static art.nu.home.Nu.valid;

/**
 * No Android dependencies. Only the installed nu_ policy classifies actions.
 * The editable program has a data-only interface with a compulsory preview.
 */
final class RoutinePlan {
    static final int CAP=8,MAX=8192;
    final Machine engine;
    final Nu compiler;
    final List<Action> verbs=new ArrayList<>();
    final String prompt,head,tail;
    static final class Action {
        final String key,label,mode,detail;
        final int index;
        final String[] triggers;
        Action(List<Object> data,int i){
            index=i/5;key=(String)data.get(i);label=(String)data.get(i+1);mode=(String)data.get(i+2);
            detail=(String)data.get(i+3);triggers=((String)data.get(i+4)).split("\\|");
        }
    }
    static final class Step {
        final Action action;
        final String arg;
        Step(Action a,String value){action=a;arg=value;}
        String line(){return action.key+(arg.isEmpty()?"":" "+arg);}
        String title(){
            if("?".equals(arg)&&action.key.matches("maps|share|sms|email|search"))return action.label+" · Ask me each time";
            if("timer".equals(action.key))return "Timer · "+duration(Integer.parseInt(arg));
            if("alarm".equals(action.key))return "Alarm · "+arg;
            if("media".equals(action.key))return "Player · "+arg;
            if("shortcut".equals(action.key))return "App shortcut · "+arg.substring(arg.lastIndexOf('|')+1);
            if("oidar".equals(action.key)&&arg.isEmpty())return "Play Oidar";
            return action.label+(arg.isEmpty()?"":" · "+arg);
        }
    }
    static final class Draft {
        String title="",body="",decision;
    }
    static final class Program {
        final String source;
        final byte[] code;
        final List<Step> steps;
        Program(String text,byte[] raw,List<Step> list){
            source=text;code=raw;steps=Collections.unmodifiableList(new ArrayList<>(list));
        }
    }
    RoutinePlan(Nu language,Machine vm){
        compiler=language;engine=vm;
        List<Object> out=event(0);valid(out.size()>=5&&out.size()%5==0,"Routine vocabulary");
        for(int i=0;i<out.size();i+=5)verbs.add(new Action(out,i));
        out=event(5);prompt=(String)out.get(0);head=(String)out.get(1);tail=(String)out.get(2);
    }
    synchronized List<Object> event(Object... args){return new ArrayList<>(engine.event(args));}
    String decide(Object... args){return (String)event(args).get(0);}
    Action get(String name){
        for(Action a:verbs)if(a.key.equals(name))return a;
        throw new IllegalArgumentException("Unknown action. Choose a step from the list.");
    }
    static final Pattern BAD=Pattern.compile("[\\p{Cc}\\p{Cf}\\p{Zl}\\p{Zp}]");
    static final Pattern BUILD=Pattern.compile("(?iu)^(?:(?:build|make|create|write|program|set up|plan)(?: me)?(?: a| an| my)? (?:new )?(?:(?:nu_|nu|phone|new) )?(?:routine|automation|workflow|sequence|task|shortcut)|(?:routine|automate|automation|workflow|build routine|new routine|automate my phone))(?=$|[ :])[: ]*");
    static final Pattern RUN=Pattern.compile("(?iu)^(?:(?:run|start|launch|do|use|begin)(?: my| the)? (?:routine|workflow|automation|task)\\s+|run (?:my )?)(.+)$");
    static final Pattern LEAD=Pattern.compile("(?iu)^(?:(?:hey |ok |okay )?auku(?:_| underscore)?\\b[,! ]*|(?:can|could|would|will) you +|please +){1,3}");
    static final Pattern DELIMITER=Pattern.compile("(?iu)(?:[, ]+(?:and +)?then[, ]+|[, ]+(?:after that|followed by)[, ]+|\\n+|;\\s+| +and +(?=(?:open|launch|set|start|check|play|pause|resume|navigate|draft|show|take|save|share|add|dial|turn|send|call|buy|delete|pay|email|text|post|publish)\\b))");
    static final Pattern CLOCK=Pattern.compile("(?iu)^(?:at +|for +)?(\\d{1,2})(?:[:. ](\\d{2}))?\\s*(a\\.?m\\.?|p\\.?m\\.?)?$");
    static final Pattern TIMER=Pattern.compile("(?iu)^(?:(?:set|start|run) +)?(?:a |an )?(.+?)\\s+timer$");
    static final Pattern PART=Pattern.compile("(?iu)\\G\\s*(?:and +)?([0-9]{1,5})[ -]*(hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)(?=$|\\s|\\d)");
    static final String[] NUMBERS={"zero","one","two","three","four","five","six","seven","eight","nine","ten","eleven","twelve","thirteen","fourteen","fifteen","sixteen","seventeen","eighteen","nineteen","twenty","thirty","forty","fifty","sixty"};
    static int word(String w){
        if("a".equals(w)||"an".equals(w))return 1;
        for(int i=0;i<NUMBERS.length;i++)if(NUMBERS[i].equals(w))return i<=20?i:20+(i-20)*10;
        return -1;
    }
    static String numbers(String raw){
        String[] parts=raw.toLowerCase(Locale.ROOT).replaceAll("(?<=[a-z0-9])-(?=[a-z])"," ").trim().split(" +");
        List<String> result=new ArrayList<>();
        for(int i=0;i<parts.length;i++){
            int n=word(parts[i]);
            if(n>=20&&i+1<parts.length){
                int small=word(parts[i+1]);
                if(small>=1&&small<10){n+=small;i++;}
            }
            result.add(n<0?parts[i]:""+n);
        }
        return String.join(" ",result);
    }
    static String clock(String value){
        String s=numbers(value);
        if("noon".equals(s))return "12:00";
        if("midnight".equals(s))return "00:00";
        Matcher match=CLOCK.matcher(s);
        valid(match.matches(),"Use a time like 7:30 am or 18:45.");
        int h=Integer.parseInt(match.group(1)),m=match.group(2)==null?0:Integer.parseInt(match.group(2));
        String indicator=match.group(3);
        valid(m<60&&h<24&&(indicator==null||h>=1&&h<=12),"That clock time is out of range.");
        if(indicator!=null)h=h%12+(indicator.startsWith("p")?12:0);
        else valid(match.group(2)!=null,"Use am, pm or a 24-hour time.");
        return String.format(Locale.ROOT,"%02d:%02d",h,m);
    }
    static int seconds(String value){
        String s=numbers(value).replaceFirst("^for +","").replace("half 1 hour","30 minutes");
        Matcher m=PART.matcher(s);int total=0,pos=0;
        while(m.find()){
            int number=Integer.parseInt(m.group(1));String unit=m.group(2);
            total+=number*(unit.startsWith("h")?3600:unit.startsWith("m")?60:1);pos=m.end();
            valid(total<=86399,"Choose less than 24 hours.");
        }
        valid(pos==s.length()&&total>0&&total<86400,"Try “timer 20 minutes” or “start a 30-second timer”.");
        return total;
    }
    static String duration(int secs){
        List<String> parts=new ArrayList<>();
        if(secs>=3600)parts.add(secs/3600+" h");
        if(secs/60%60!=0)parts.add(secs/60%60+" min");
        if(secs%60!=0)parts.add(secs%60+" s");
        return String.join(" ",parts);
    }
    static String safeName(String raw){
        String s=raw.trim();
        valid(!s.isEmpty()&&s.length()<=48&&!Command.appKey(s).isEmpty()&&!BAD.matcher(s).find(),"Use a name with 1 to 48 characters.");
        return s;
    }
    static String clean(String s){
        return s.trim().replaceAll(" +"," ").replaceFirst("(?iu) +please[.?!]*$","").replaceFirst("[.!?]+$","").trim();
    }
    Draft route(String raw,Set<String> names){
        Draft d=new Draft();d.body=LEAD.matcher(raw.trim()).replaceFirst("").trim();
        String key=Command.plain(d.body);
        boolean exact=key.matches("(?:my |open |show |show my |manage |phone |auku_? )?(?:routines|workflows|automations|phone routines|phone tasks|tasks|routine builder|task builder)");
        Matcher b=BUILD.matcher(d.body),r=RUN.matcher(clean(d.body));
        boolean builder=b.find(),saved=false;
        if(!builder&&r.matches()){
            String name=r.group(1).replaceFirst("(?iu) +routine$","").trim();
            if(names.contains(Command.appKey(name))||key.matches("^(?:run|start|launch|do|use|begin)(?: my| the)? (?:routine|workflow|automation|task) .*")){
                d.title=name;saved=true;
            }
        }
        if(!saved&&!builder&&key.endsWith(" routine")){
            String title=clean(d.body).replaceFirst("(?iu)^(?:my |start my |start |run my |run |do my |do |begin |launch )?","").replaceFirst("(?iu) routine$","").trim();
            if(names.contains(Command.appKey(title))){d.title=title;saved=true;}
        }
        if(exact){d.body="";d.decision="list";return d;}
        if(key.matches("(?:my |show |read |open |show my |auku_? )?(?:saved notes|private notes|notes in auku|auku notes)")){d.decision="notes";return d;}
        if(builder){
            d.body=d.body.substring(b.end()).trim();
            Matcher label=Pattern.compile("(?iu)^(?:called|named) +[“\"]?(.{1,48}?)[”\"]?(?:\\s*[:,]\\s*| +(?:to|that|which|for) +|$)(.*)$").matcher(d.body);
            if(label.matches()){d.title=label.group(1).trim();d.body=label.group(2).trim();}
            d.body=d.body.replaceFirst("(?iu)^(?:to |that |which |for )","").trim();
        }
        boolean multi=DELIMITER.matcher(d.body).find()&&canStart(d.body);
        boolean single=key.matches("^(?:(?:set|start|run) (?:a |an )?(?:timer|alarm)\\b.*|(?:timer|alarm|draft (?:a |an )?(?:text|sms|email|message)|sms draft|email draft|compose (?:text|sms|email)|navigate to|take me to|directions to|get directions to|show directions to|dial|save a note|note down|take a note|write a note saying|calendar event|add a calendar event|wake me (?:up )?at|play (?:on |in )?oidar|play rv48|share text|use shortcut) .*)")||
            (TIMER.matcher(key).matches()&&key.matches("^(?:start|run|set|a |an |\\d).*"))||key.equals("play oidar");
        d.decision=decide(4,1,builder?1:0,saved?1:0,multi?1:0,single?1:0);
        return d;
    }
    boolean canStart(String raw){
        String first=DELIMITER.split(raw,2)[0].trim();
        Matcher time=TIMER.matcher(first);
        if(time.matches())return true;
        String s=Command.plain(first);
        for(Action a:verbs)for(String match:a.triggers)
            if(match.startsWith("=")?s.equals(match.substring(1)):s.equals(match)||s.startsWith(match+" "))return true;
        return false;
    }
    List<String> split(String prompt,boolean suggested){
        String text=prompt.replace("\r\n","\n").trim();
        valid(!text.isEmpty()&&text.length()<=1600,"Describe up to eight steps.");
        if(suggested)text=text.replaceFirst("(?i)^(\u0060\u0060\u0060[^\\n]*\\n)","").replaceFirst("\\n\u0060\u0060\u0060$","");
        List<String> parts=new ArrayList<>();
        boolean literal=false;
        int pos=0;
        for(int i=0;i<text.length();i++){
            char ch=text.charAt(i);
            if((ch=='"'||ch=='“'||ch=='”')&&(i==0||text.charAt(i-1)!='\\'))literal=!literal;
            if(literal)continue;
            if(" ,;\n".indexOf(ch)<0)continue;
            Matcher cut=DELIMITER.matcher(text).region(i,text.length());
            if(!cut.lookingAt())continue;
            parts.add(text.substring(pos,i));i=cut.end()-1;pos=i+1;
        }
        valid(!text.matches("(?isu).*(?:^|\\s)(?:then|and then|after that|followed by)[, .!?]*$"),"Add the next step after then.");
        valid(!literal,"Close the quotation marks in the step.");
        parts.add(text.substring(pos));
        valid(parts.size()<=CAP,"Use up to eight steps in each routine.");
        return parts;
    }
    List<Step> parse(String text,boolean suggested){
        List<String> pieces=split(text,suggested);
        List<Step> steps=new ArrayList<>();
        for(String item:pieces){
            String words=item.trim().replaceFirst("^(?:[-*•] |\\d+[.)] +)","").replaceFirst("(?iu)^(?:first[, ]+|please +)","").trim();
            try{steps.add(phrase(words,pieces.size()));}
            catch(IllegalArgumentException issue){throw new IllegalArgumentException("Step "+(steps.size()+1)+" · "+issue.getMessage());}
        }
        return steps;
    }
    static String unquote(String s){
        if(s.length()>=2&&(s.startsWith("\"")&&s.endsWith("\"")||s.startsWith("“")&&s.endsWith("”")))return s.substring(1,s.length()-1).trim();
        return s;
    }
    Step phrase(String raw,int count){
        valid(raw.length()<=400&&!BAD.matcher(raw).find(),"Use one plain action on each line.");
        String words=raw.trim().replaceAll(" +"," ");
        String test=clean(words).toLowerCase(Locale.ROOT);
        Matcher timer=TIMER.matcher(test);
        if(timer.matches()&&!test.matches("^(?:open|launch|show|note|share|draft|play|search) .*"))
            return validate("timer",""+seconds(timer.group(1)),count);
        Action found=null;int longest=-1;String arg="";
        for(Action a:verbs)for(String trigger:a.triggers){
            boolean exact=trigger.startsWith("=");String token=exact?trigger.substring(1):trigger;
            if(token.length()<=longest||!(test.equals(token)||!exact&&test.startsWith(token+" ")))continue;
            found=a;longest=token.length();
            boolean retain=a.key.matches("sms|share|email|note|show|calendar");
            String input=retain?words:clean(words);
            arg=input.length()>longest?input.substring(longest).trim():"";
            if(!exact&&a.key.matches("maps|share|sms|email|search")&&words.endsWith(" ?")&&words.length()==token.length()+2)arg="?";
            if(exact)arg="";
        }
        valid(found!=null,"I don’t know that action. Try a step from the list.");
        String key=found.key;
        arg=unquote(arg);
        if("song".equals(key)&&Command.appKey(arg).matches("oidar|ohdar|oydar|oidarr|oyder|oider")){key="oidar";arg="";}
        switch(key){
            case "timer":arg=""+seconds(arg);break;
            case "alarm":arg=clock(arg);break;
            case "open":
                arg=arg.replaceFirst("(?iu) +app$","");
                if(arg.equalsIgnoreCase("music"))arg="Oidar";
                break;
            case "song":
                if(arg.matches("(?iu).+ (?:on|in) (?:oidar|rv48)")){
                    key="oidar";arg=arg.replaceFirst("(?iu) (?:on|in) (?:oidar|rv48)$","");
                }else if(arg.equalsIgnoreCase("music")||arg.isEmpty()){key="oidar";arg="";}
                break;
            case "media":arg=test.startsWith("skip")?"next":test.split(" ")[0];break;
            case "panel":
                arg=test.contains("bluetooth")?"bluetooth":test.contains("wi")?"wifi":test.contains("cast")?"cast":"volume";
                break;
            case "dial":arg=arg.replaceAll("[ ()-]","");break;
        }
        return validate(key,arg,count);
    }
    Step validate(String key,String arg,int count){
        Action a=get(key);
        valid(arg.equals(arg.trim())&&!BAD.matcher(arg).find()&&arg.getBytes(StandardCharsets.UTF_8).length<=1280,"Use plain text without hidden characters.");
        int n=0;boolean good=!arg.isEmpty();
        switch(key){
            case "show":case "note":case "sms":case "email":case "share":break;
            case "maps":case "search":case "song":case "calendar":good=good&&arg.length()<=180;break;
            case "open":good=good&&arg.length()<=96&&!Command.appKey(arg).isEmpty()&&!arg.contains("://");break;
            case "oidar":good=arg.length()<=96;break;
            case "media":good=arg.matches("pause|resume|next|previous|stop");break;
            case "news":case "time":good=arg.isEmpty();break;
            case "panel":good=arg.matches("bluetooth|wifi|volume|cast");break;
            case "dial":good=arg.matches("\\+?[0-9]{3,15}");break;
            case "shortcut":
                good=arg.matches("[A-Za-z0-9_.]{3,138}\\|[0-9a-f]{64}\\|[^|]{1,80}");
                valid(good,"Choose an app shortcut with Add step.");
                break;
            case "timer":
                good=arg.matches("[1-9][0-9]{0,4}");if(good)n=Integer.parseInt(arg);
                valid(good&&n<86400,"Use 1 to 86399 seconds.");break;
            case "alarm":
                good=arg.matches("(?:[01][0-9]|2[0-3]):[0-5][0-9]");
                valid(good,"Use a 24-hour time, such as 07:30.");
                n=Integer.parseInt(arg.substring(0,2))*60+Integer.parseInt(arg.substring(3));break;
            default:good=false;
        }
        String decision=decide(2,a.index,arg.length(),good?1:0,count,n);
        valid(decision.equals(a.mode)&&!"reject".equals(decision),"Check the details for "+a.label+".");
        return new Step(a,arg);
    }
    static String quote(String s){return "\""+s.replace("\\","\\\\").replace("\"","\\\"")+"\"";}
    String write(List<Step> steps){
        valid(!steps.isEmpty()&&steps.size()<=CAP,"Use one to eight steps.");
        StringBuilder text=new StringBuilder(head);
        for(Step step:steps)text.append(decide(1,quote(validate(step.action.key,step.arg,steps.size()).line())));
        text.append(tail);return text.toString();
    }
    Program build(String text,boolean suggested){return compile(write(parse(text,suggested)));}
    Program compile(String source){
        valid(source.length()<=MAX&&!source.contains("\u0000"),"Program too long or contains an invalid character.");
        String text=compiler.notation(source,false);
        int part=0;boolean halt=false;
        for(String raw:text.split("\\r?\\n")){
            String line=raw.trim();
            if(line.isEmpty()||line.startsWith("#"))continue;
            valid(!halt,"Remove commands after halt.");
            if(line.equals("halt")){halt=true;continue;}
            if(part%2==0)valid(line.startsWith("push ")&&line.substring(5).trim().startsWith("\""),"Start each action with push and a quoted instruction.");
            else valid(line.equals("print"),"Put print after each push.");
            valid(++part<=2*CAP,"Use up to eight actions.");
        }
        valid(halt&&part%2==0&&part>0,"Use push and print pairs. Finish with halt.");
        byte[] code=compiler.compile(source);
        List<Object> labels=compiler.run(code);
        valid(labels.size()==part/2,"Action list differs from this source.");
        List<Step> steps=new ArrayList<>();
        for(Object output:labels){
            valid(output instanceof String,"Use a text action.");
            String s=(String)output;int at=s.indexOf(' ');
            Step step=validate(at<0?s:s.substring(0,at),at<0?"":s.substring(at+1),labels.size());
            valid(step.line().equals(s),"Check extra spaces in this action.");
            steps.add(step);
        }
        return new Program(source,code,steps);
    }
    String gate(boolean foreground,boolean unlocked,boolean approved,boolean cancelled,int at,int n,String mode,boolean ready,boolean confirmed,int age){
        return decide(3,foreground?1:0,unlocked?1:0,approved?1:0,cancelled?1:0,at,n,mode,ready?1:0,confirmed?1:0,age);
    }
}
