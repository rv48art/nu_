                for(String dir:new String[]{"Nu_art_haru_nu_pipi","Nu_art_nu_home"}){
                    for(boolean full:new boolean[]{false,true}){
                        for(int part=0;part<=32;part++){
                            String expected=part==0?dir+".apk":(full?dir+"-":"")+"config.harures"+part+".apk";
                            need(expected.equals(ProductIntegrity.factoryName(engine,dir,part,full)),"Factory filename "+part);
                        }
                    }
                }
                for(String dir:new String[]{"../Game","Nu_x/y","Nu_","Nu_a.b","Nu_x\\y","Nu_x:z"}){
                    try{ProductIntegrity.factoryName(engine,dir,1,true);need(false,"Unexpected game folder");}
                    catch(java.io.IOException good){need(true,"Rejected unsafe folder");}
                }
                for(int part:new int[]{-1,33}){
                    try{ProductIntegrity.factoryName(engine,"Nu_art",part,true);need(false,"Unexpected split");}
                    catch(java.io.IOException good){need(true,"Rejected split number");}
                }
