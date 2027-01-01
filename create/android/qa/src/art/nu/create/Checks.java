// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.create;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.webkit.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.io.*;
import java.util.*;

public final class Checks extends Instrumentation{
    Create app;File qa;int count;String where;
    public void onCreate(Bundle b){super.onCreate(b);start();}
    void say(String s){Bundle b=new Bundle();b.putString("stream",s+"\n");sendStatus(1,b);}
    void need(boolean yes,String title){if(!yes)throw new AssertionError(title);count++;}
    void ui(Runnable r){
        AtomicReference<Throwable> fail=new AtomicReference<>();
        runOnMainSync(()->{try{r.run();}catch(Throwable e){fail.set(e);}});
        if(fail.get()!=null)throw new AssertionError("UI",fail.get());
    }
    String js(String script)throws Exception{
        CountDownLatch done=new CountDownLatch(1);
        AtomicReference<String> result=new AtomicReference<>();
        ui(()->app.web.evaluateJavascript(script,s->{result.set(s);done.countDown();}));
        if(!done.await(15,TimeUnit.SECONDS))throw new AssertionError("renderer time");
        return result.get();
    }
    void check(String q)throws Exception{
        need("true".equals(js("Boolean("+q+")")),q);
    }
    void await(String q)throws Exception{
        for(int i=0;i<80;i++){
            if("true".equals(js("Boolean("+q+")"))){count++;return;}
            SystemClock.sleep(150);
        }
        throw new AssertionError(q+" · "+js("document.readyState+' '+document.body.innerText.slice(0,100)"));
    }
    void shot(String name)throws Exception{
        waitForIdleSync();SystemClock.sleep(650);
        CountDownLatch done=new CountDownLatch(1);
        AtomicReference<Bitmap> pic=new AtomicReference<>();AtomicInteger code=new AtomicInteger(-1);
        ui(()->{
            View v=app.getWindow().getDecorView();
            Bitmap b=Bitmap.createBitmap(v.getWidth(),v.getHeight(),Bitmap.Config.ARGB_8888);
            pic.set(b);
            PixelCopy.request(app.getWindow(),b,rc->{code.set(rc);done.countDown();},new Handler(Looper.getMainLooper()));
        });
        need(done.await(10,TimeUnit.SECONDS)&&code.get()==PixelCopy.SUCCESS,"shot");
        try(OutputStream out=new FileOutputStream(new File(qa,name+".png"))){
            need(pic.get().compress(Bitmap.CompressFormat.PNG,100,out),"screenshot");
            pic.get().recycle();
        }
    }
    void select(String mode)throws Exception{
        where=mode;
        js("document.querySelector('[data-mode="+mode+"]').click();scrollTo(0,0)");
        check("document.documentElement.scrollWidth<=innerWidth+1");
    }
    @Override public void onStart(){
        boolean passed=false;
        try{
            where="lab";
            need(Build.FINGERPRINT.contains("generic")||Build.HARDWARE.startsWith("ranchu")||Build.PRODUCT.contains("sdk"),"emulator-only test");
            qa=new File(getTargetContext().getExternalFilesDir(null),"local-checks");qa.mkdirs();
            Intent start=new Intent(getTargetContext(),Create.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TASK);
            app=(Create)startActivitySync(start);
            PackageInfo appInfo=app.getPackageManager().getPackageInfo(app.getPackageName(),PackageManager.GET_PERMISSIONS);
            need(appInfo.requestedPermissions==null||appInfo.requestedPermissions.length==0,"permissions");
            for(String s:Arrays.asList("https://example.com/","file:///tmp/test","content://other/1",
                Create.SITE+"/index.html?x=1",Create.SITE+"/../index.html",Create.SITE+"/Rules/Trail.nu",Create.SITE+".example.com/index.html")){
                need(!Create.allowed(s)&&app.resource(s).getStatusCode()==403,"origin denied");
            }
            for(String part:Create.PARTS){
                WebResourceResponse r=app.resource(Create.SITE+"/"+part);
                need(r.getStatusCode()==200&&r.getData().read()!=-1,"asset "+part);r.getData().close();
            }
            for(String n:Arrays.asList("file.exe","../out.nu","A.docx.png","con.nu","bad\nname.html","aux.svg","a:b.png")){
                try{Create.safeName(n);throw new AssertionError(n);}catch(IOException ok){count++;}
            }
            need(Create.safeName("Lantern trail.nufile").equals("Lantern trail.nufile"),"safe name");
            try{Create.read(new ByteArrayInputStream(new byte[Create.LIMIT+1]));throw new AssertionError("size");}catch(IOException ok){count++;}
            where="ready";
            await("document.documentElement.dataset.ready==='1'");
            ui(()->{
                need(app.endpoint!=null,"export port");
                WebSettings s=app.web.getSettings();
                need(!s.getAllowContentAccess()&&!s.getAllowFileAccess()&&s.getBlockNetworkLoads(),"blocked access");
                need(Create.PAGE.equals(app.web.getUrl()),"origin");
            });
            say("WebView "+WebView.getCurrentWebViewPackage().versionName);
            select("draw");check("document.querySelector('#paper')&&document.querySelectorAll('.layer').length>0");
            check("document.fonts.check('16px NuMono')");
            shot("Drawing");
            where="save";
            IntentFilter filterSave=new IntentFilter(Intent.ACTION_CREATE_DOCUMENT);
            filterSave.addCategory(Intent.CATEGORY_OPENABLE);filterSave.addDataType("*/*");
            ActivityMonitor cancel=addMonitor(filterSave,new ActivityResult(Activity.RESULT_CANCELED,null),true);
            js("document.querySelector('#save').click()");
            SystemClock.sleep(1200);
            say("Save picker hits "+cancel.getHits()+" operation "+app.operation+" notice "+js("document.querySelector('#toast').textContent.slice(0,120)"));
            await("document.querySelector('#toast').textContent.includes('cancelled')");
            need(cancel.getHits()==1&&app.operation==0&&app.pending==null,"cancel export cleanup");
            removeMonitor(cancel);
            IntentFilter filterOpen=new IntentFilter(Intent.ACTION_OPEN_DOCUMENT);
            filterOpen.addCategory(Intent.CATEGORY_OPENABLE);filterOpen.addDataType("*/*");
            ActivityMonitor chooser=addMonitor(filterOpen,new ActivityResult(Activity.RESULT_CANCELED,null),true);
            js("document.querySelector('#open').click()");SystemClock.sleep(440);
            need(chooser.getHits()==1&&app.operation==0,"cancel import");
            removeMonitor(chooser);
            select("game");check("document.querySelector('#level-check')!==null");
            shot("Level");
            js("document.querySelector('#test').click();document.querySelector('.nu-arrows button:last-child').click()");
            check("document.querySelector('.nu-game .nu-note').textContent.includes('1 moves')");
            check("nuCloseTransient()");
            select("app");js("document.querySelector('.nu-go').click()");
            check("document.querySelector('.nu-score span').textContent==='1'");shot("App");
            select("site");js("document.querySelector('.nu-grid button').click()");check("document.querySelector('details').open");
            select("code");js("document.querySelector('#test').click()");
            check("document.querySelector('#result').textContent.length>0");
            js("const qaNode=document.querySelector('#editor');qaNode.value='push 12\\nsquare\\nprint\\nhalt';qaNode.dispatchEvent(new Event('input'));document.querySelector('#test').click();scrollTo(0,0)");
            check("document.querySelector('#result').textContent==='144'");shot("Code");
            check("nuMachine(PACK.tokens).run('push 5\\nsquare\\nprint\\nhalt')[0]===25");
            js("NuPack.wrap('Test','json','Hello').then(b=>NuPack.unwrap(b,'nufile')).then(d=>document.documentElement.dataset.check=NuPack.read(d.data))");
            await("document.documentElement.dataset.check==='Hello'");
            check("!nuCloseTransient()");
            passed=true;
        }catch(Throwable failure){say("FAILED "+where+"\n"+android.util.Log.getStackTraceString(failure));}
        finally{
            if(app!=null)ui(app::finish);
            Bundle result=new Bundle();result.putString("stream",(passed?"PASS":"FAIL")+" nu_ Create · "+count+" checks\n");
            finish(passed?Activity.RESULT_OK:Activity.RESULT_CANCELED,result);
        }
    }
}
