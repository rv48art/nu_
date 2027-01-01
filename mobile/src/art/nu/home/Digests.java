// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;
import java.util.regex.*;
import java.text.*;

/** Local passage selection. Text stays out of instructions and prompts. */
final class Digests {
    static final int CAP=2200000,MAX_SECTIONS=1500,MAX_ENTRY=320000;
    static final class Book {
        final List<String> titles=new ArrayList<>(),sections=new ArrayList<>();
        int count,skipped;
        boolean clipped;
        void add(String name,String s){
            if(clipped)return;
            String value=clean(s);
            if(value.length()==0){skipped++;return;}
            int max=CAP-count;
            if(sections.size()==MAX_SECTIONS||max<=0){clipped=true;return;}
            if(value.length()>max){value=value.substring(0,safe(value,max));clipped=true;}
            int start=0;
            while(start<value.length()){
                if(sections.size()>=MAX_SECTIONS){clipped=true;break;}
                int end=safe(value,Math.min(start+MAX_ENTRY,value.length()));
                if(end<value.length()){
                    int stop=value.lastIndexOf(' ',end);
                    if(stop>start+MAX_ENTRY/2)end=stop;
                }
                String heading=clean(name);
                if(heading.length()>120)heading=heading.substring(0,safe(heading,120));
                sections.add(value.substring(start,end));
                titles.add(heading);count+=end-start;start=end;
            }
        }
        void write(DataOutputStream out)throws IOException{
            out.writeInt(0x4e554231);out.writeInt(sections.size());out.writeBoolean(clipped);out.writeInt(skipped);
            for(int i=0;i<sections.size();i++){
                out.writeUTF(titles.get(i));
                byte[] b=sections.get(i).getBytes("UTF-8");
                out.writeInt(b.length);out.write(b);
            }
        }
        static Book read(DataInputStream in)throws IOException{
            if(in.readInt()!=0x4e554231)throw new IOException("Cannot read document");
            Book b=new Book();
            int size=in.readInt(),bytes=0;boolean partial=in.readBoolean();b.skipped=in.readInt();
            if(size<1||size>MAX_SECTIONS||b.skipped<0||b.skipped>100000)throw new IOException("No readable text in this document.");
            for(int j=0;j<size;j++){
                String name=in.readUTF();int n=in.readInt();
                if(name.length()>120||n<1||n>MAX_ENTRY*4||(bytes+=n)>CAP*4)throw new IOException("Invalid document section.");
                byte[] v=new byte[n];in.readFully(v);
                String s=new String(v,"UTF-8");
                if(s.length()>MAX_ENTRY||b.count+s.length()>CAP)throw new IOException("Document text limit.");
                b.add(name,s);
            }
            if(b.sections.size()!=size)throw new IOException("Section mismatch.");
            b.clipped=partial;
            return b;
        }
    }
    static int safe(String s,int n){return n>0&&n<s.length()&&Character.isHighSurrogate(s.charAt(n-1))?n-1:n;}
    static String clean(String s){
        StringBuilder out=new StringBuilder(Math.min(s.length(),CAP));
        boolean gap=false;
        for(int i=0;i<s.length();i++){
            char ch=s.charAt(i);
            if(Character.isWhitespace(ch)||Character.isSpaceChar(ch)||Character.isISOControl(ch)||Character.getType(ch)==Character.FORMAT){
                gap=true;continue;
            }
            if(gap&&out.length()>0)out.append(' ');gap=false;
            out.append(ch);
        }
        return out.toString();
    }
    static final String COMMON=" the a an are it is as of was were will should with and or but so that he his she her us we our my me they their them to be can in on if then these there that this for from some which only by at not all has have had more into also you your about do would did der die das den dem ein eine und ist von zu des le la un une les des et pour en du dans que los las una con del el uma como por com ";
    static final Pattern TERMS=Pattern.compile("[\\p{L}\\p{M}]{2,40}");
    static boolean cjk(char c){
        return c>=0x3400&&c<=0x9fff||c>=0x3040&&c<=0x30ff||c>=0xac00&&c<=0xd7af;
    }
    static List<String> tokens(String sentence){
        Matcher m=TERMS.matcher(sentence.toLowerCase(Locale.ROOT));
        ArrayList<String> result=new ArrayList<>();
        while(m.find()){
            String t=m.group();
            if(cjk(t.charAt(0))){
                for(int i=0;i+1<t.length();i+=2)result.add(t.substring(i,i+2));
            }else if(!COMMON.contains(" "+t+" "))result.add(t);
        }
        return result;
    }
    static final class Pick {
        final int index,offset,end,location;
        String line;int score;
        Pick(int i,int p,int e,int loc,String s){index=i;offset=p;end=e;location=loc;line=s;}
        String ref(Book book){return book.titles.get(index)+"   ·   "+(location*100/Math.max(1,book.count))+"%";}
        String context(Book b){
            String s=b.sections.get(index);
            int l=safe(s,Math.max(0,offset-370)),r=safe(s,Math.min(end+460,s.length()));
            return (l>0?"…":"")+s.substring(l,r).trim()+(r<s.length()?"…":"");
        }
    }
    static void cancelled()throws InterruptedException{if(Thread.currentThread().isInterrupted())throw new InterruptedException();}
    static List<Pick> choose(Book book,int size,String focus,Machine vm)throws Exception{
        if(size<1||size>16||focus.length()>100||book.count==0)throw new IOException("Add text first.");
        Set<String> want=new HashSet<>(tokens(focus));
        if(!focus.trim().isEmpty()&&want.isEmpty())throw new IOException("Use a topic with a few meaningful letters.");
        HashMap<String,Integer> counts=new HashMap<>();
        int page=0,base=0;
        List<Pick> candidates=new ArrayList<>();
        BreakIterator sentence=BreakIterator.getSentenceInstance(Locale.getDefault());
        for(String text:book.sections){
            cancelled();
            sentence.setText(text);int a=sentence.first();
            for(int e=sentence.next();e!=BreakIterator.DONE;e=sentence.next()){
                if(candidates.size()>=44000){book.clipped=true;break;}
                if((candidates.size()&127)==0)cancelled();
                // Very long runs and unusual punctuation are handled in bounded pieces.
                while(a<e){
                    int end=safe(text,Math.min(a+460,e));
                    if(end<e){int split=text.lastIndexOf(' ',end);if(split>a+200)end=split;}
                    while(a<end&&text.charAt(a)==' ')a++;
                    String value=text.substring(a,end).trim();
                    if(value.length()>=6){
                        for(String key:tokens(value)){
                            if(counts.size()<48000||counts.containsKey(key))counts.put(key,counts.getOrDefault(key,0)+1);
                        }
                        candidates.add(new Pick(page,a,end,base+a,value));
                    }
                    a=end;
                    if(candidates.size()>=44000)break;
                }
                a=e;
            }
            base+=text.length();page++;
            if(candidates.size()>=44000)break;
        }
        if(candidates.isEmpty())return Collections.emptyList();
        int bucketCount=Math.min(candidates.size(),size),total=0;
        int range=candidates.get(candidates.size()-1).location+1;
        HashMap<Integer,List<Pick>> buckets=new HashMap<>();
        for(Pick p:candidates){
            if((total++&127)==0)cancelled();
            int length=p.line.length(),symbols=0,cjk=0;
            for(int i=0;i<length;i++){
                char c=p.line.charAt(i);
                if(cjk(c))cjk++;
                if(!Character.isLetter(c)&&!Character.isWhitespace(c))symbols++;
            }
            int slot=Math.min(bucketCount-1,p.location*bucketCount/range);
            int closeness=(int)Math.max(0,100-200*Math.abs((double)p.location*bucketCount/range-slot-.5));
            int tp=0,weight=0;
            Set<String> distinct=new HashSet<>(tokens(p.line));
            for(String term:distinct){
                int f=counts.getOrDefault(term,1);
                weight+=Math.min(10,Math.max(0,f-1));
                if(want.contains(term))tp++;
            }
            int density=Math.min(100,10*weight/Math.max(4,distinct.size()));
            int relevance=want.isEmpty()?-1:tp*100/want.size();
            int noise=(symbols*100>length*36||p.line.contains("http://")||p.line.contains("https://")||p.line.contains("......"))?1:0;
            int punctuation=".。!！?？।؟".indexOf(p.line.charAt(length-1))>=0?1:0;
            p.score=((Long)vm.event(length,density,p.offset<90?1:0,punctuation,closeness,noise,cjk*3>length?1:0,relevance).get(0)).intValue();
            if(p.score>0)buckets.computeIfAbsent(slot,k->new ArrayList<>()).add(p);
        }
        HashSet<String> seen=new HashSet<>();List<Pick> chosen=new ArrayList<>();
        for(List<Pick> b:buckets.values())b.sort((a,c)->Integer.compare(c.score,a.score));
        for(int round=0;chosen.size()<size&&round<400;++round){
            boolean more=false;
            for(int slot=0;slot<bucketCount;slot++){
                List<Pick> options=buckets.get(slot);
                if(options==null||options.size()<=round)continue;
                more=true;
                Pick p=options.get(round);
                if(seen.add(p.line.toLowerCase(Locale.ROOT)))chosen.add(p);
                if(chosen.size()==size)break;
            }
            if(!more)break;
        }
        chosen.sort(Comparator.comparingInt(p->p.location));
        return chosen;
    }
}
