                for(int mask=0;mask<16;mask++){
                    boolean file=(mask&1)!=0,delta=(mask&2)!=0,large=(mask&4)!=0,medium=(mask&8)!=0;
                    int p=art.nu.policy.Rules.evaluate(app,"Database","exclusive",file!=delta,"cld",delta,"large",large,"medium",medium);
                    need(p==((file==delta)?0:delta?4:large?3:medium?2:1),"Database decision "+mask);
                }
                long unit=1024L*1024L;
                long[] samples={1,4*unit,4*unit+1,48*unit,48*unit+1,100*unit};
                for(int i=0;i<samples.length;i++){
                    int action=Engine.verificationPolicy(app,true,false,samples[i]);
                    need(Engine.verificationSeconds(action)==(i<2?90:i<4?150:240),"Bounded verification time");
                }
                for(int code:new int[]{0,4,5,-1}){
                    boolean invalid=false;
                    try{Engine.verificationSeconds(code);}catch(IOException ok){invalid=true;}
                    need(invalid,"Rejected ambiguous file choice");
                }
                String label="<a href=\"/docs/security/bulletin/2026/2026-12-01\">English</a>";
                String page="<nav>"+label+label+"</nav><table><tr><th>Month</th></tr>"+
                    table.replace("2026-12-01<br>",label+"</td><td>2026-12-01<br>")+"</table>";
                need("2026-12-05".equals(ReleaseStatus.bulletin(page,now)),"Ignore navigation and repeated translations");
                for(String changed:new String[]{page.replace("12-01\">English","11-01\">English"),page+dec,page.replace("2026-12-","2026-13-")}){
                    boolean bad=false;
                    try{ReleaseStatus.bulletin(changed,now);}catch(IOException expected){bad=true;}
                    need(bad,"Ambiguous or impossible dates");
                }
