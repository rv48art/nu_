// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.create;

import android.app.*;
import android.content.*;
import android.database.Cursor;
import android.graphics.Color;
import android.net.Uri;
import android.os.*;
import android.provider.OpenableColumns;
import android.util.Base64;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import org.json.JSONObject;

/** A single in-package editor. No Internet permission, exported provider or JavaScript interface. */
public final class Create extends Activity {
    static final String SITE="https://create.nu.invalid", PAGE=SITE+"/index.html";
    static final int OPEN=4101,PHOTO=4102,SAVE=4103,LIMIT=8389632;
    static final List<String> PARTS=Arrays.asList("index.html","theme.css","programs.js","face.js","machine.js",
        "container.js","experience.js","drawing.js","editor.js","NuMono-Regular.ttf");
    final ExecutorService queue=Executors.newSingleThreadExecutor();
    FrameLayout frame;
    WebView web;
    WebMessagePort endpoint;
    int operation;
    byte[] pending;
    boolean dead;
    static String kind(String name) throws IOException {
        String ext=name.substring(name.lastIndexOf('.')+1);
        switch(ext){
            case "nufile":return "application/x-nu-file";
            case "nuapp":return "application/x-nu-program";
            case "nuimg":return "image/x-nu-image";
            case "json":return "application/json";
            case "html":return "text/html";
            case "nu":return "application/octet-stream";
            case "svg":return "image/svg+xml";
            case "png":return "image/png";
            default:throw new IOException("Unknown format.");
        }
    }
    static String safeName(String name) throws IOException {
        if(!name.matches("[\\p{L}\\p{M}\\p{N} _()+,\\[\\]&'-]{1,40}\\.(?:nu|nufile|nuapp|nuimg|json|html|png|svg)")||
            name.substring(0,name.indexOf('.')).trim().isEmpty()||name.matches("(?i)(?:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])\\..*"))
            throw new IOException("Choose a different file name.");
        return name;
    }
    static boolean allowed(String url) {
        return url!=null && url.startsWith(SITE+"/") && PARTS.contains(url.substring((SITE+"/").length()));
    }
    static WebResourceResponse blocked(){
        return new WebResourceResponse("text/plain","UTF-8",403,"Local only",
            Collections.singletonMap("Cache-Control","no-store"),new ByteArrayInputStream(new byte[0]));
    }
    WebResourceResponse resource(String url){
        if(!allowed(url))return blocked();
        String path=url.substring((SITE+"/").length());
        try{
            String mime=path.endsWith(".js")?"application/javascript":path.endsWith(".css")?"text/css":
                path.endsWith(".ttf")?"font/ttf":"text/html";
            Map<String,String> headers=new HashMap<>();
            headers.put("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self' data:; img-src blob: data:; connect-src 'none'; object-src 'none'; base-uri 'none'; frame-src 'none'; frame-ancestors 'none'; form-action 'none'");
            headers.put("X-Content-Type-Options","nosniff");
            headers.put("Cache-Control","no-store");
            return new WebResourceResponse(mime,path.endsWith(".ttf")?null:"UTF-8",200,"OK",headers,getAssets().open("app/"+path));
        }catch(IOException e){return blocked();}
    }
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        frame=new FrameLayout(this);
        frame.setBackgroundColor(Color.BLACK);
        frame.setOnApplyWindowInsetsListener((v,i)->{
            v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());
            return i;
        });
        setContentView(frame);
        web=new WebView(this);
        web.setBackgroundColor(Color.BLACK);
        frame.addView(web,new FrameLayout.LayoutParams(-1,-1));
        WebSettings settings=web.getSettings();
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setBlockNetworkLoads(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setGeolocationEnabled(false);
        settings.setSupportMultipleWindows(false);
        settings.setSaveFormData(false);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        settings.setDomStorageEnabled(true);
        CookieManager.getInstance().setAcceptCookie(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebChromeClient(new WebChromeClient(){
            @Override public void onPermissionRequest(PermissionRequest req){req.deny();}
            @Override public boolean onShowFileChooser(WebView view,ValueCallback<Uri[]> cb,FileChooserParams config){
                cb.onReceiveValue(null);return true;
            }
        });
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){return true;}
            @Override public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest r){
                return "GET".equals(r.getMethod())?resource(r.getUrl().toString()):blocked();
            }
            @Override public void onPageFinished(WebView w,String url){
                if(dead||!PAGE.equals(url)||!PAGE.equals(w.getUrl())||endpoint!=null)return;
                WebMessagePort[] pair=w.createWebMessageChannel();
                endpoint=pair[0];
                endpoint.setWebMessageCallback(new WebMessagePort.WebMessageCallback(){
                    @Override public void onMessage(WebMessagePort port,WebMessage m){
                        if(port!=endpoint||dead||!PAGE.equals(web.getUrl()))return;
                        receive(m.getData());
                    }
                });
                w.postWebMessage(new WebMessage("nu_ export",new WebMessagePort[]{pair[1]}),Uri.parse(SITE));
            }
            @Override public boolean onRenderProcessGone(WebView view,RenderProcessGoneDetail detail){
                if(!dead){Toast.makeText(Create.this,"Reopen Create to load the last draft.",Toast.LENGTH_LONG).show();finish();}
                return true;
            }
        });
        settings.setJavaScriptEnabled(true);
        web.loadUrl(PAGE);
    }
    void send(String value){
        if(!dead&&endpoint!=null&&PAGE.equals(web.getUrl()))endpoint.postMessage(new WebMessage(value));
    }
    void receive(String data){
        if(data==null||operation!=0)return;
        if("open".equals(data)||"photo".equals(data)){
            operation="open".equals(data)?OPEN:PHOTO;
            Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType(operation==PHOTO?"image/*":"*/*").putExtra(Intent.EXTRA_LOCAL_ONLY,true);
            try{startActivityForResult(i,operation);}catch(RuntimeException e){failRead();}
            return;
        }
        if(data.length()>11200000){send("failed");return;}
        operation=SAVE;
        queue.execute(()->{
            try{
                JSONObject msg=new JSONObject(data);
                String name=safeName(msg.getString("name"));
                byte[] bytes=Base64.decode(msg.getString("content"),Base64.NO_WRAP);
                if(bytes.length==0||bytes.length>LIMIT)throw new IOException();
                String mime=kind(name);
                runOnUiThread(()->{
                    if(dead)return;
                    pending=bytes;
                    Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                        .setType(mime).putExtra(Intent.EXTRA_TITLE,name).putExtra(Intent.EXTRA_LOCAL_ONLY,true);
                    try{startActivityForResult(i,SAVE);}catch(RuntimeException e){finishSave("failed");}
                });
            }catch(Exception e){runOnUiThread(()->finishSave("failed"));}
        });
    }
    void finishSave(String status){pending=null;operation=0;send(status);}
    void failRead(){operation=0;send("{\"error\":\"Choose a local file up to 8 MiB.\"}");}
    static byte[] read(InputStream src) throws IOException{
        ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] part=new byte[32768];int n;
        while((n=src.read(part))!=-1){
            if(n<=0||n>LIMIT-out.size())throw new IOException();out.write(part,0,n);
        }
        if(out.size()==0)throw new IOException();
        return out.toByteArray();
    }
    @Override protected void onActivityResult(int request,int result,Intent value){
        super.onActivityResult(request,result,value);
        if(operation==0||request!=operation||dead)return;
        Uri uri=result==RESULT_OK&&value!=null?value.getData():null;
        if(uri==null||!"content".equals(uri.getScheme())||uri.getAuthority()==null){
            if(request==SAVE)finishSave("cancelled");else operation=0;
            return;
        }
        if(request==SAVE){
            byte[] data=pending;pending=null;
            if(data==null){finishSave("failed");return;}
            queue.execute(()->{
                try(ParcelFileDescriptor fd=getContentResolver().openFileDescriptor(uri,"rw")){
                    if(fd==null||fd.getStatSize()>0)throw new IOException();
                    try(OutputStream stream=new ParcelFileDescriptor.AutoCloseOutputStream(fd)){
                        stream.write(data);stream.flush();
                    }
                    runOnUiThread(()->finishSave("saved"));
                }catch(Exception e){runOnUiThread(()->finishSave("failed"));}
            });
        }else{
            queue.execute(()->{
                try{
                    String name=null;
                    try(Cursor cur=getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){
                        if(cur!=null&&cur.moveToFirst())name=cur.getString(0);
                    }
                    if(name==null||name.length()>512)throw new IOException();
                    byte[] data;
                    try(InputStream src=getContentResolver().openInputStream(uri)){
                        if(src==null)throw new IOException();data=read(src);
                    }
                    String msg=new JSONObject().put("name",name).put("content",Base64.encodeToString(data,Base64.NO_WRAP))
                        .put("photo",request==PHOTO).toString();
                    runOnUiThread(()->{operation=0;send(msg);});
                }catch(Exception e){runOnUiThread(this::failRead);}
            });
        }
    }
    @Override public void onBackPressed(){
        if(web==null||!PAGE.equals(web.getUrl())){finish();return;}
        web.evaluateJavascript("typeof nuCloseTransient==='function' && nuCloseTransient()",s->{if(!"true".equals(s))finish();});
    }
    @Override protected void onDestroy(){
        dead=true;
        if(endpoint!=null)endpoint.close();
        queue.shutdown();
        if(web!=null){frame.removeView(web);web.stopLoading();web.destroy();web=null;}
        pending=null;
        super.onDestroy();
    }
}
