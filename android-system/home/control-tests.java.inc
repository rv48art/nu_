            else if(suite.equals("phone")){
                for(int mask=0;mask<8;mask++){
                    boolean cell=(mask&1)!=0,wifi=(mask&2)!=0,bt=(mask&4)!=0;
                    List<Object> rows=h.destinations(cell,wifi,bt);
                    require(rows.size()==4*(13+(cell?2:0)+(wifi?1:0)+(bt?1:0)),"Phone controls");
                    require(rows.contains("dial")==cell&&rows.contains("sim")==cell,"Telephony filter");
                    require(rows.contains("wifi")==wifi&&rows.contains("bt")==bt,"Network filter");
                    for(int nuIndex=0;nuIndex<rows.size();nuIndex+=4){
                        String id=(String)rows.get(nuIndex);
                        if(!id.equals("section"))require(Home.setting(id).startsWith("android."),"System entry");
                    }
                }
                boolean safe=false;
                try{Home.setting("text from outside");}catch(IllegalArgumentException ex){safe=true;}
                require(safe,"Only built-in destinations");
                ui(h::phone);checkPage("phone");snap("Phone");
                ui(h::about);checkPage("about");snap("About");
                ui(h::home);snap("Home");
            }
