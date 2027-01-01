            else if(suite.equals("navigation")){
                for(int navBits=0;navBits<16;navBits++){
                    boolean voice=(navBits&8)!=0, root=(navBits&4)!=0, other=(navBits&2)!=0, main=(navBits&1)!=0;
                    String navExpected=voice?"cancelVoice":(!root?"up":(other?"firstPage":(main?"stayHome":"background")));
                    String value=h.backAction(voice,root,other,main);
                    require(value.equals(navExpected),"Navigation state "+navBits);
                    require(h.backAction(voice,root,other,main).equals(value),"Repeat state "+navBits);
                }
                say("16 Home routes and 16 cached decisions");
            }
