// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import org.json.*;
import java.util.*;

final class Recording {
    static final int SONG=0,STATION=1,FEED=2,TV=3,LIST=4,LOCAL=5,EPISODE=6,BREAK=7;
    final int kind,index;
    final long seconds;
    final boolean video;
    final String key,title,by,url,art;
    Recording(int kind,String id,String name,String byline,String link,boolean movie,int number,long length,String picture){
        this.kind=kind;this.key=id;title=OidarRules.clean(name,190);by=OidarRules.clean(byline,152);
        url=link;video=movie;index=number;seconds=length;art=picture;
    }
    static Recording bookmark(int kind,String name,String url){
        String original=OidarRules.domain(url);
        return new Recording(kind,UUID.randomUUID().toString(),name.isEmpty()?original:name,original,url,kind==TV,-1,0,"");
    }
    Recording change(int k,String name,String address){
        String domain=OidarRules.domain(address);
        return new Recording(k,key,name.isEmpty()?domain:name,domain,address,k==TV,-1,0,"");
    }
    static Recording local(String name,String url,boolean video){
        return new Recording(LOCAL,UUID.randomUUID().toString(),name,video?"Local video":"Local audio",url,video,-1,0,"");
    }
    boolean live(){return kind==STATION||kind==TV;}
    boolean collection(){return kind==FEED||kind==LIST;}
    boolean local(){return kind==LOCAL;}
    boolean file(){return kind==SONG||kind==LOCAL||kind==BREAK;}
    String where(){return kind==EPISODE?"episode "+title:by;}
    JSONObject json()throws Exception{
        return new JSONObject().put("k",kind).put("id",key).put("name",title).put("address",url).put("video",video);
    }
    static Recording restored(JSONObject row){
        try{
            int k=row.getInt("k");String id=row.getString("id"),location=row.getString("address"),name=row.getString("name");
            boolean file=k==LOCAL;
            if(k<1||k>5||!id.matches("[0-9a-f-]{36}")||name.isEmpty()||location.length()>4096)return null;
            boolean valid=file?location.startsWith("content://")&&!location.contains("\n"):OidarRules.valid(location);
            if(!valid)return null;
            boolean vid=file?row.optBoolean("video"):k==TV;
            return new Recording(k,id,name,file?(vid?"Local video":"Local audio"):OidarRules.domain(location),location,vid,-1,0,"");
        }catch(Exception e){return null;}
    }
}
