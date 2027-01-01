// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import java.io.IOException;
import java.nio.file.*;
import java.time.LocalDate;
import java.nio.charset.StandardCharsets;

public final class BulletinChecks {
    static final LocalDate NOW=LocalDate.of(2026,12,29);
    static String one(String month){
        return "<tr><td><a href=\"/docs/security/bulletin/2026/2026-"+month+"-01\">One</a></td>"+
            "<td>2026-"+month+"-01<br>\n   2026-"+month+"-05</td></tr>";
    }
    static String latest(String doc)throws Exception{
        return Bulletins.latest(doc,NOW,"2026-12-05",1048576);
    }
    static void pass(String doc)throws Exception{
        if(!"2026-12-05".equals(latest(doc)))throw new AssertionError("Wrong official date");
    }
    public static void main(String[] args)throws Exception{
        String a=one("11"),b=one("12"),c=one("10");
        String body=a+b+c;
        String link="<a href=\"/docs/security/bulletin/2026/2026-12-01\">English</a>";
        String prefix="<nav>"+link+link+"</nav><table><tr><th>Month</th></tr>";
        String translated=body.replace("2026-12-01<br>",link+"</td><td>2026-12-01<br>");
        pass(body);
        pass(c+b+a);
        pass(b+a);
        pass(prefix+translated);
        pass(translated.replace("<br>","<br />"));
        pass(translated.replace("<tr>","<tr class=\"month\">"));
        pass(new String(Files.readAllBytes(Paths.get(args[0])),StandardCharsets.UTF_8));
        String[] cases={null,"",a,b,a+c,b+b,body+b,body.replace("2026-12-05","2026-12-04"),
            body.replace("2026-12-01<br>","2026-11-01<br>"),
            body.replace("/2026/2026-12","/2025/2026-12"),
            body.replace("2026-12-","2026-13-"),
            body.replace("2026-12-","2026-00-"),
            body+one("01").replace("2026","2028"),
            a+translated,body+one("01").replace("2026","2027").replace("-05","-06"),
            translated.replace("12-01\">English","11-01\">English"),
            body.replace("2026-12-05</td>","2026-12-05</td><td>2026-12-01<br>2026-12-05</td>"),
            body.replace("2026-12-01\">One","2026-12-01\"><b>One</b>"),
            body.substring(0,body.length()-5),a+"<tr>"+c+b,body+"<tr>"+new String(new char[70000])+"</tr>",
            new String(new char[1048577])+body,prefix+link+link};
        for(int i=0;i<cases.length;++i){
            try{latest(cases[i]);throw new AssertionError("Accepted invalid case "+i);}
            catch(IOException expected){}
        }
        System.out.println("PASS captured Google table and 6 controls. Rejected "+cases.length+" malformed or unconfirmed tables.");
    }
}
