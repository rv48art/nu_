// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.text.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.io.*;
import java.net.*;
import javax.net.ssl.HttpsURLConnection;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
import org.json.*;

/** One reviewed prompt. Remote answers are inert, with no tool or chat access. */
final class Peers {
    static final ExecutorService IO=Executors.newFixedThreadPool(2);
    static final int CAP=262144;
    final Auku owner;
    final Home h;
    final Machine gate;
    boolean api;
    String address="",model="",text="",reply="",notice="",source="";
    EditText endpointField,modelField,promptField,secretField;
    Request inFlight;
    Peers(Auku a){owner=a;h=a.h;gate=a.packageProgram("Peers");}
    static boolean endpoint(String value){
        try{
            if(value.length()>512||value.isEmpty()||!WebSearch.link(value).equals(value))return false;
            URI u=new URI(value);
            String path=u.getRawPath();
            return u.getRawQuery()==null&&u.getRawFragment()==null&&path!=null&&
                path.matches("(?:/[a-zA-Z0-9._-]+)*/chat/completions")&&!path.contains("/.")&&!path.contains("..");
        }catch(Exception e){return false;}
    }
    static boolean modelName(String id){
        return id.length()<=128&&id.matches("[A-Za-z0-9][A-Za-z0-9_.:/@+\\-]*");
    }
    synchronized String policy(int mode,int length,boolean https,String name,boolean confirmed){
        return (String)gate.event(mode,length,https?1:0,modelName(name)?name.length():0,confirmed?1:0).get(0);
    }
    static final class Request {
        final String url,model,prompt;
        volatile HttpsURLConnection http;
        volatile boolean cancelled;
        Request(String u,String m,String text){url=u;model=m;prompt=text;}
        void cancel(){
            cancelled=true;HttpsURLConnection c=http;
            if(c!=null)IO.execute(c::disconnect);
        }
        byte[] body()throws Exception{
            if(!endpoint(url)||!modelName(model)||prompt.isEmpty()||prompt.length()>4000)throw new IOException();
            JSONObject msg=new JSONObject().put("role","user").put("content",prompt);
            return new JSONObject().put("model",model).put("stream",false)
                    .put("messages",new JSONArray().put(msg)).toString().getBytes(StandardCharsets.UTF_8);
        }
        String parse(byte[] packet)throws Exception{
            if(packet.length>CAP||packet.length==0)throw new IOException();
            JSONObject response=new JSONObject(new String(packet,StandardCharsets.UTF_8));
            JSONObject message=response.getJSONArray("choices").getJSONObject(0).getJSONObject("message");
            if(!"assistant".equals(message.optString("role","assistant"))||
               !(message.get("content") instanceof String))throw new IOException();
            String output=message.getString("content").replaceAll("[\\p{Cf}\\p{Cc}&&[^\\n\\t]]","").trim();
            if(output.length()>12000)output=output.substring(0,11968)+"\n\n[Reply shortened]";
            if(output.isEmpty())throw new IOException();
            return output;
        }
        String send(String credential)throws Exception{
            byte[] data=body();
            if(!credential.isEmpty()&&!credential.matches("[A-Za-z0-9_.~+/=:\\-]{1,2048}"))throw new IOException();
            if(cancelled)throw new IOException();
            HttpsURLConnection c=(HttpsURLConnection)new URL(url).openConnection();
            http=c;
            try{
                if(cancelled)throw new IOException();
                c.setInstanceFollowRedirects(false);c.setUseCaches(false);
                c.setReadTimeout(33000);c.setConnectTimeout(7000);
                c.setRequestMethod("POST");c.setDoOutput(true);
                c.setRequestProperty("Content-Type","application/json; charset=utf-8");
                c.setRequestProperty("Accept","application/json");c.setRequestProperty("Accept-Encoding","identity");
                c.setFixedLengthStreamingMode(data.length);
                if(!credential.isEmpty())c.setRequestProperty("Authorization","Bearer "+credential);
                if(cancelled)throw new IOException();
                try(OutputStream out=c.getOutputStream()){out.write(data);}
                int code=c.getResponseCode();
                if(code!=200)throw new ProviderStatus(code);
                if(c.getContentLengthLong()>CAP)throw new IOException();
                try(InputStream in=c.getInputStream();ByteArrayOutputStream buf=new ByteArrayOutputStream()){
                    byte[] tmp=new byte[8192];int n;
                    while((n=in.read(tmp))!=-1){
                        if(cancelled||buf.size()+n>CAP)throw new IOException();
                        buf.write(tmp,0,n);
                    }
                    return parse(buf.toByteArray());
                }
            }finally{http=null;c.disconnect();}
        }
    }
    static final class ProviderStatus extends IOException {
        final int code;
        ProviderStatus(int code){this.code=code;}
    }
    void stop(){
        if(inFlight!=null){inFlight.cancel();inFlight=null;}
        if(secretField!=null){secretField.setText("");secretField=null;}
    }
    void clear(){
        stop();api=false;address=model=text=reply=notice=source="";
        promptField=endpointField=modelField=null;
    }
    void privateField(EditText e){
        e.setSaveEnabled(false);e.setSaveFromParentEnabled(false);
        e.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        if(android.os.Build.VERSION.SDK_INT>=30)e.setImportantForContentCapture(View.IMPORTANT_FOR_CONTENT_CAPTURE_NO_EXCLUDE_DESCENDANTS);
        e.setImeOptions(e.getImeOptions()|android.view.inputmethod.EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING);
    }
    void open(){
        h.screen("peers",()->owner.open(false));h.heading("Other AI");
        h.pair(api?"Another app":"✓  Another app",()->{api=false;reply=notice="";open();},
            api?"✓  Service":"Service",()->{api=true;reply=notice="";open();});
        h.gap(17);h.add(h.label(api?"Ask a service":"Choose an app",25,h.fg,true));h.gap(8);
        h.hint(api?"Use a trusted HTTPS service that supports Chat Completions. A provider can retain your message and charge for usage.":"Write a new message. Android will let you pick an app that accepts shared text. Continue there for its answer.");
        h.gap(14);
        if(api){
            h.add(h.tag("Full service address"));h.gap(7);
            endpointField=h.field(address,"https://…/v1/chat/completions",false,512);privateField(endpointField);
            endpointField.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);
            endpointField.setTypeface(h.regular);
            h.edits(endpointField,v->address=v.trim());h.add(endpointField);h.gap(12);
            modelField=h.field(model,"Model ID",false,128);privateField(modelField);
            modelField.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            modelField.setTypeface(h.regular);
            h.edits(modelField,v->model=v.trim());h.add(modelField);h.gap(12);
            secretField=h.field("","Temporary access token, if needed",false,2048);
            secretField.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
            secretField.setTypeface(h.regular);
            privateField(secretField);
            h.add(secretField);h.gap(6);
            h.hint("Use a short-lived token issued for this service. It is cleared on send or when you leave this screen. Avoid permanent keys.");h.gap(14);
        }
        h.add(h.tag("Only this message"));h.gap(7);
        promptField=h.field(text,"Message to share",true,4000);privateField(promptField);promptField.setMinLines(3);
        h.edits(promptField,v->text=v);h.add(promptField);h.gap(13);
        h.add(h.pill(api?"Review request":"Review message",true,this::review));h.gap(10);
        if(!notice.isEmpty()){h.hint(notice);h.gap(8);}
        h.add(h.pill("Clear and disconnect",false,()->{clear();open();}));h.gap(14);
        h.hint("auku_ keeps local answers on this device. This connection has no automatic access to chat history, learning, files, apps or commands. The provider can see your IP address.");
    }
    Intent share(String prompt){
        return new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT,prompt);
    }
    void review(){
        h.hide();
        final boolean useApi=api;
        final String query=text.trim(),url=address,name=model;
        String decision=policy(api?1:0,query.length(),endpoint(url),name,false);
        if(!"review".equals(decision)){
            h.note(decision.equals("empty")?"Write a message first.":decision.equals("model")?"Check the service model ID.":"Use a full HTTPS address ending in /chat/completions without a query or credentials.");return;
        }
        final int token=h.generation;
        String detail=api?("Send your message and optional access token to\n"+url+"\n\nModel  ·  "+name+"\nCharges may apply."): "You will choose an app to receive this message. The reply stays in that app.";
        h.ask(api?"Send this request?":"Choose an app?",detail+"\n\n"+query,api?"Send once":"Choose app",()->{
            if(h.paused||h.generation!=token||api!=useApi||!query.equals(text.trim())||!url.equals(address)||!name.equals(model))return;
            String action=policy(api?1:0,query.length(),endpoint(address),model,true);
            if(action.equals("chooser")){
                owner.profile.step("Peers.nu","Opened the system sharing panel with one reviewed message.");
                if(!h.start(Intent.createChooser(share(query),"Send to another app")))h.note("No app can receive shared text.");
            }else if(action.equals("chat")&&secretField!=null){
                String pass=secretField.getText().toString().trim();secretField.setText("");
                send(new Request(url,name,query),pass);
            }
        });
    }
    void send(Request request,String pass){
        reply=notice="";source=URI.create(request.url).getHost()+"  ·  "+request.model;
        h.screen("askingPeer",this::open);h.heading("Other AI");h.hint(source);h.gap(15);
        h.add(h.label("Waiting for the service…",22,h.fg,true));h.gap(16);
        h.add(h.pill("Stop waiting",false,this::open));h.gap(12);
        h.hint("Stopping cannot recall a message the provider has received.");
        inFlight=request;
        owner.profile.step("Peers.nu","Sent one approved message to a selected service.");
        IO.execute(()->{
            String result="",error="";
            try{result=request.send(pass);}
            catch(ProviderStatus problem){error="The service returned HTTP "+problem.code+". Check its address, model, quota and access.";}
            catch(Exception e){error="Could not read a chat reply. Check the connection, endpoint and service format.";}
            final String answer=result,summary=error;
            h.main.post(()->{
                if(request.cancelled||h.paused||h.isDestroyed()||inFlight!=request)return;
                inFlight=null;
                if(!policy(2,answer.length(),false,"",summary.isEmpty()).equals("read-only")){
                    notice=summary.isEmpty()?"The service did not return plain text.":summary;open();return;
                }
                showReply(answer);
            });
        });
    }
    void showReply(String answer){
        reply=answer;
        h.screen("peerReply",this::open);h.heading("Other AI");
        h.add(h.label("External reply",25,h.fg,true));h.gap(6);
        h.hint(source);h.gap(14);h.hint("This response came from the selected provider. Check its claims before relying on them.");h.gap(12);
        TextView value=h.label(answer,17,h.fg,false);value.setTextIsSelectable(true);value.setLineSpacing(h.dp(5),1.01f);
        h.add(value);h.gap(15);h.add(h.pill("New message",true,()->{reply=text="";open();}));h.gap(9);
        h.add(h.pill("Clear and disconnect",false,()->{clear();owner.open(false);}));
        owner.profile.step("Peers.nu","Displayed the reply as text. No actions ran.");
    }
}
