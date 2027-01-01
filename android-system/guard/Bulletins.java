// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import java.io.IOException;
import java.time.LocalDate;
import java.util.HashSet;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Only the first cell of a bulletin row supplies its identity. The table
 * may have translation links and the page also has a large navigation area. */
final class Bulletins {
    private static final Pattern ROW=Pattern.compile("(?i)<tr(?:\\s[^<>]{0,256})?>");
    private static final Pattern HEADER=Pattern.compile(
        "\\s*<td(?:\\s[^<>]{0,256})?>\\s*<a\\s+href=\"/docs/security/bulletin/(20[0-9]{2})/(20[0-9]{2}-[0-9]{2})-01\"[^<>]{0,256}>[^<>]{1,160}</a>\\s*</td>");
    private static final Pattern LEVEL=Pattern.compile(
        "<td>\\s*(20[0-9]{2}-[0-9]{2})-01\\s*<br\\s*/?>\\s*(20[0-9]{2}-[0-9]{2})-05\\s*</td>");
    private static final Pattern DAY=Pattern.compile("/docs/security/bulletin/(20[0-9]{2})/(20[0-9]{2}-[0-9]{2})-01\"");
    private static void require(boolean good)throws IOException{
        if(!good)throw new IOException("Unable to confirm the published Android patch level.");
    }
    static String latest(String doc,LocalDate today,String baseline,int limit)throws IOException{
        require(doc!=null && doc.length()>0 && doc.length()<=limit && today!=null);
        Set<String> seen=new HashSet<>();
        LocalDate newest=null;
        int checked=0;
        String listed="";
        Matcher rows=ROW.matcher(doc);
        int start=0;
        while(rows.find(start)){
            int a=rows.end(), b=doc.indexOf("</tr>",a);
            require(b>=a && b-a<=65536);
            start=b+5;
            String row=doc.substring(a,b);
            require(!ROW.matcher(row).find());
            Matcher first=HEADER.matcher(row);
            if(!first.lookingAt()){
                // A changed identity on a newer row is a failed comparison.
                Matcher stray=DAY.matcher(row);
                while(stray.find())require(stray.group(2).compareTo("2026-01")<0);
                continue;
            }
            String month=first.group(2);
            if(month.compareTo("2026-01")<0)continue;
            require(month.startsWith(first.group(1)+"-") && seen.add(month));
            LocalDate day;
            try{day=LocalDate.parse(month+"-05");}
            catch(java.time.DateTimeException bad){throw new IOException("Invalid bulletin date.");}
            require(!day.isAfter(today.plusDays(10)));
            if(listed.compareTo(month)<0)listed=month;
            Matcher refs=DAY.matcher(row);
            while(refs.find())require(first.group(1).equals(refs.group(1)) && month.equals(refs.group(2)));
            Matcher pair=LEVEL.matcher(row);
            if(!pair.find())continue;
            require(month.equals(pair.group(1)) && month.equals(pair.group(2)) && !pair.find());
            if(newest==null || day.isAfter(newest))newest=day;
            checked++;
        }
        require(checked>=2 && newest!=null && newest.toString().compareTo(baseline)>=0 &&
                newest.toString().equals(listed+"-05"));
        return newest.toString();
    }
    private Bulletins(){}
}
