    static int verificationPolicy(android.content.Context app,boolean cvd,boolean cld,long bytes)throws IOException{
        return Rules.evaluate(app,"Database","exclusive",cvd!=cld,"cld",cld,"large",bytes>48L*1024*1024,"medium",bytes>4L*1024*1024);
    }
    static int verificationSeconds(int action)throws IOException{
        if(action==1)return 90;
        if(action==2)return 150;
        if(action==3)return 240;
        throw new IOException("Cannot select a signed database to verify.");
    }
    String verifySeeds()throws Exception{
        StringBuilder result=new StringBuilder();
        for(String group:DB){
            check();
            File f=new File(db,group+".cvd"),local=new File(db,group+".cld");
            need((!f.exists()||f.isFile()&&f.length()>0) && (!local.exists()||local.isFile()&&local.length()>0),
                "Missing or empty "+group+" data. Check for updates.");
            int action=verificationPolicy(app,f.isFile(),local.isFile(),f.length());
            if(action==4){
                result.append(group).append(" uses an incremental update (CLD). No full CVD signature to check. ");
                continue;
            }
            need(action!=0,"Cannot identify one active "+group+" database. Check for updates.");
            Run r;
            try{r=call("sigtool",Arrays.asList("--info="+f),verificationSeconds(action),null);}
            catch(java.util.concurrent.TimeoutException timeout){
                check();
                throw new IOException("Verification of "+group+" timed out. Let storage activity finish and try Check engine again.",timeout);
            }
            need(r.code==0&&r.log.contains("Verification OK"),"Could not verify "+group);
            result.append(group).append(" verified. ");
        }
        return result.toString();
    }
