            else if(suite.equals("release")||suite.equals("bulletin")){
                Context app=getTargetContext();
                for(int mask=0;mask<16;mask++){
                    boolean a=(mask&1)!=0,b=(mask&2)!=0,c=(mask&4)!=0,d=(mask&8)!=0;
                    int result=art.nu.policy.Rules.evaluate(app,"Release","known",a,"behind",b,"live",c,"same",d);
                    need(result==(!a?0:b?1:!c?4:d?2:3),"Reference decision "+mask);
                }
                String stub="<tr><td><a href=\"/docs/security/bulletin/2026/2026-11-01\">November</a></td><td>2026-11-01<br>\n 2026-11-05</td></tr>";
                String dec=stub.replace("-11-","-12-");
                String table=stub+dec+stub.replace("-11-","-10-");
                java.time.LocalDate now=java.time.LocalDate.of(2026,12,28);
                need("2026-12-05".equals(ReleaseStatus.bulletin(table,now)),"Unsorted dates");
                for(String bad:new String[]{"",stub,stub+stub,table.replace("-12-05","-12-06"),
                     table.replace("-12-01<br>","-11-01<br>"),table+dec.replace("2026","2028")}){
                    try{ReleaseStatus.bulletin(bad,now);need(false,"Accept invalid bulletin");}catch(IOException ok){need(true,"Rejected bulletin");}
                }
                String valid="{\"alpha_version\":\"164.0a1\", \"version\":\"162.0.2\"}";
                need("162.0.2".equals(ReleaseStatus.mozilla(valid)),"Stable channel");
                for(String bad:new String[]{"{}","<html>",valid+"!",valid.replace("162.0.2","100.0.8"),
                     valid.replace("alpha_version","version"),valid.replace("162.0.2","163.0b1")}){
                    boolean failed=false;
                    try{ReleaseStatus.mozilla(bad);}catch(Exception ok){failed=true;}
                    need(failed,"Rejected other channel");
                }
                need(ReleaseStatus.compare("162.0.10","162.0.2")>0,"Numeric versions");
                need(ReleaseStatus.compare("162.1","162.1.0")==0,"Trailing zero");
                need(ReleaseStatus.evaluate(app,true,"2026-11-05","2026-12-05",false)==1,"Newer bulletin known offline");
                need(ReleaseStatus.evaluate(app,true,"2026-11-05","2026-12-05",true)==1,"Verified newer bulletin");
                need(ReleaseStatus.evaluate(app,true,"2026-12-05","2026-12-05",false)==4,"Saved reference");
                need(ReleaseStatus.evaluate(app,true,"2026-12-05","2026-12-05",true)==2,"Same date");
                need(ReleaseStatus.evaluate(app,true,"2026-02-30","2026-12-05",true)==0,"Invalid date");
                need(ReleaseStatus.evaluate(app,false,"164.0a1","162.0.2",true)==0,"Not a stable number");
                need(ReleaseStatus.evaluate(app,false,"162.1","162.0.2",true)==3,"Higher version");
                need(ReleaseStatus.evaluate(app,false,null,"162.0.2",false)==0,"Absent browser");
                try{ReleaseStatus.read(new ByteArrayInputStream(new byte[8]),7);need(false,"Over limit");}catch(IOException good){need(true,"Over limit");}
                try{ReleaseStatus.read(new ByteArrayInputStream(new byte[]{(byte)0x80}),1);need(false,"Invalid encoding");}catch(IOException good){need(true,"Invalid encoding");}
                String patch=ReleaseStatus.devicePatch(),browser=ReleaseStatus.installedFirefox(app);
                say("Installed patch "+patch+" · Firefox "+browser);
                need("2026-11-05".equals(patch)&&"162.0.2".equals(browser),"Expected Android 17 emulator");
                if(suite.equals("bulletin")){
                    ReleaseStatus data=ReleaseStatus.load();
                    say("Android bulletin "+data.patch+" · Firefox "+data.browser);
                    need(data.patch!=null&&data.browser!=null,"Public reference comparison");
                    need(ReleaseStatus.evaluate(app,true,patch,data.patch,true)==1,"Android needs review");
                    need(ReleaseStatus.evaluate(app,false,browser,data.browser,true)==2||ReleaseStatus.evaluate(app,false,browser,data.browser,true)==1,"Latest stable or newer available");
                }
            }
