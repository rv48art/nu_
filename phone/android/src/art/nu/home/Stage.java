// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.content.res.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.view.accessibility.*;
import java.util.*;
import java.io.*;

/** Display list, touch and accessibility bridge for self-contained nu_ applications.
 * Rectangles are logical units, adjusted for the display cutout at draw time. */
abstract class Stage extends View {
    final Phone h;
    NuScene vm;
    final float width,height;
    final Paint ink=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
    final Typeface textFace,medium,bold,mono;
    static final int PAPER=0xfff5f6f7,COAL=0xff0a0b0e,SMOKE=0xffa6acb9,WHITE=0xffffffff;
    Canvas c;
    float scale=1,ox,oy,time;
    long last;
    final ArrayList<Hit> zones=new ArrayList<>();
    final int[] owner=new int[32],startX=new int[32],startY=new int[32];
    int zoneCount,hover=-1,focused=-1,lastView=-1;
    boolean[] held=new boolean[32];
    boolean reduced;
    Stage(Phone h,NuScene s,int w,int ht){
        super(h);this.h=h;vm=s;width=w;height=ht;
        textFace=mono=getResources().getFont(art.nu.type.R.font.nu_mono);
        medium=Typeface.create(textFace,500,false);
        bold=Typeface.create(textFace,Typeface.BOLD);
        Arrays.fill(owner,-1);setClickable(true);
        ink.setStrokeCap(Paint.Cap.ROUND);ink.setStrokeJoin(Paint.Join.ROUND);
        reduced=!android.animation.ValueAnimator.areAnimatorsEnabled();
    }
    abstract void paint();
    abstract void signal(String command,NuScene data);
    void result(int request,Intent data){}
    void resumeHost(){last=0;}
    void pauseHost(){last=0;}
    void closeHost(){}
    boolean key(boolean down,int key,KeyEvent e){return false;}
    int interval(){return 0;}
    int clearColor(){return COAL;}
    int adjust(int code,int x,int y){return code;}
    void dispatch(int event,int id,int x,int y,int ptr,int dt,int force,int extra){h.dispatch(event,id,x,y,ptr,dt,force,extra);}
    void press(int id){
        Hit hit=find(id);
        if(hit==null)return;
        int x=(int)hit.rect.centerX(),y=(int)hit.rect.centerY();
        dispatch(NuScene.DOWN,id,x,y,0,0,75,0);
        dispatch(NuScene.UP,id,x,y,0,0,0,0);
        dispatch(NuScene.TAP,id,x,y,0,0,75,0);
    }
    // Slow software GPUs can spend hundreds of milliseconds compositing tiny
    // paths. If that persists, rasterize one bounded frame on the CPU and let
    // the compositor present a single opaque layer. Touch always uses display
    // coordinates, including when a cutout or multi-window changes the viewport.
    int late,delay=-1;
    long frames;
    boolean compact,lowMemory;
    Bitmap surface;
    Canvas drawing;
    Rect target=new Rect();
    Paint display=new Paint(Paint.FILTER_BITMAP_FLAG);
    void arrange(int w,int h){
        int bw=Math.max(1,w),bh=Math.max(1,h);
        if(surface!=null&&target.width()==bw&&target.height()==bh)return;
        drawing=null;surface=null;
        float ratio=Math.min(1f,(float)Math.sqrt(980000d/((double)bw*bh)));
        try{
            surface=Bitmap.createBitmap(Math.max(1,Math.round(bw*ratio)),Math.max(1,Math.round(bh*ratio)),Bitmap.Config.ARGB_8888);
            surface.setHasAlpha(false);surface.setDensity(Bitmap.DENSITY_NONE);
            drawing=new Canvas(surface);
            target.set(0,0,bw,bh);
        }catch(OutOfMemoryError insufficient){lowMemory=true;compact=false;surface=null;drawing=null;}
    }
    @Override protected void onDraw(Canvas canvas){
        if(h.failed||vm==null)return;
        long ms=SystemClock.uptimeMillis();
        if(!lowMemory&&!compact&&last!=0&&delay>=0){
            late=ms-last-delay>61?late+1:Math.max(0,late-1);
            if(late>=5)compact=true;
        }
        int elapsed=last==0?0:(int)Math.min(64,Math.max(0,ms-last));
        last=ms;
        if(h.live&&elapsed>0){
            time=(time+elapsed*.001f)%3600;
            dispatch(NuScene.TICK,0,0,0,0,elapsed,0,0);
        }
        if(h.failed)return;
        int padX=getPaddingLeft(),padY=getPaddingTop();
        float w=getWidth()-padX-getPaddingRight(),ht=getHeight()-padY-getPaddingBottom();
        scale=Math.max(.1f,Math.min(w/width,ht/height));
        ox=padX+(w-width*scale)*.5f;oy=padY+(ht-height*scale)*.5f;
        if(compact)arrange(getWidth(),getHeight());
        zoneCount=0;c=compact?drawing:canvas;c.drawColor(clearColor());
        int before=c.save();
        if(compact)c.scale(surface.getWidth()/(float)target.width(),surface.getHeight()/(float)target.height());
        c.translate(ox,oy);c.scale(scale,scale);
        try{
            paint();
            if(lastView!=vm.i(0)){lastView=vm.i(0);hover=focused=-1;sendAccessibilityEvent(AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED);}
            Hit active=find(focused);
            if(active!=null)stroke(active.rect.left-3,active.rect.top-3,active.rect.width()+6,active.rect.height()+6,10,WHITE,2);
        }catch(RuntimeException error){post(()->h.failure(error));}
        finally{c.restoreToCount(before);c=null;}
        if(compact)canvas.drawBitmap(surface,null,target,display);
        frames++;
        if(h.live&&!h.failed){
            int pause=interval();delay=pause;
            if(pause==0)postInvalidateOnAnimation();
            else if(pause>0)postInvalidateDelayed(pause);
        }
    }
    static int alpha(int color,int a){return (color&0xffffff)|(Math.min(Math.max(a,0),255)<<24);}
    static int mix(int a,int b,float f){
        f=Math.max(0,Math.min(1,f));
        return Color.rgb((int)(Color.red(a)*(1-f)+Color.red(b)*f),(int)(Color.green(a)*(1-f)+Color.green(b)*f),(int)(Color.blue(a)*(1-f)+Color.blue(b)*f));
    }
    static float wave(double v){return (float)Math.sin(v);}
    static float cos(double v){return (float)Math.cos(v);}
    void fill(int color){ink.setStyle(Paint.Style.FILL);ink.setShader(null);ink.setColor(color);}
    void background(int start,int end){
        ink.setStyle(Paint.Style.FILL);ink.setColor(WHITE);
        ink.setShader(new LinearGradient(0,0,0,height,start,end,Shader.TileMode.CLAMP));
        c.drawRect(-width,-height,width*2,height*2,ink);ink.setShader(null);
    }
    void grad(float x,float y,float w,float h,float r,int a,int b){
        fill(WHITE);ink.setShader(new LinearGradient(x,y,x+w*.12f,y+h,a,b,Shader.TileMode.CLAMP));
        c.drawRoundRect(x,y,x+w,y+h,r,r,ink);ink.setShader(null);
    }
    void line(float ax,float ay,float bx,float by,int color,float size){
        ink.setShader(null);ink.setStyle(Paint.Style.STROKE);ink.setStrokeWidth(size);ink.setColor(color);c.drawLine(ax,ay,bx,by,ink);
    }
    void rect(float x,float y,float w,float h,float r,int color){fill(color);c.drawRoundRect(x,y,x+w,y+h,r,r,ink);}
    void stroke(float x,float y,float w,float h,float r,int color,float size){
        fill(color);ink.setStyle(Paint.Style.STROKE);ink.setStrokeWidth(size);c.drawRoundRect(x,y,x+w,y+h,r,r,ink);
    }
    void dot(float x,float y,float r,int color){fill(color);c.drawCircle(x,y,r,ink);}
    void ring(float x,float y,float r,int color,float size){
        fill(color);ink.setStyle(Paint.Style.STROKE);ink.setStrokeWidth(size);c.drawCircle(x,y,r,ink);
    }
    void glow(float x,float y,float r,int color){
        if(r<=0)return;fill(WHITE);
        ink.setShader(new RadialGradient(x,y,r,color,color&0xffffff,Shader.TileMode.CLAMP));
        c.drawCircle(x,y,r,ink);ink.setShader(null);
    }
    void ellipse(float x,float y,float rx,float ry,int color){fill(color);c.drawOval(x-rx,y-ry,x+rx,y+ry,ink);}
    final Path polygon=new Path();
    void poly(int color,float... p){
        polygon.rewind();polygon.moveTo(p[0],p[1]);for(int i=2;i<p.length;i+=2)polygon.lineTo(p[i],p[i+1]);
        polygon.close();fill(color);c.drawPath(polygon,ink);
    }
    void type(String s,float x,float y,float size,Typeface face,int color,Paint.Align a,float max){
        if(s==null)return;
        fill(color);ink.setTypeface(face);ink.setTextSize(size);ink.setTextAlign(a);
        float len=ink.measureText(s);
        if(max>0&&len>max)ink.setTextSize(size*max/len);
        c.drawText(s,x,y-(ink.ascent()+ink.descent())*.5f,ink);
    }
    void txt(String s,float x,float y,float size,int color){type(s,x,y,size,medium,color,Paint.Align.LEFT,0);}
    void center(String s,float x,float y,float size,int color){type(s,x,y,size,medium,color,Paint.Align.CENTER,0);}
    void end(String s,float x,float y,float size,int color){type(s,x,y,size,medium,color,Paint.Align.RIGHT,0);}
    void tag(String s,float x,float y,float size,int color){type(s,x,y,size,mono,color,Paint.Align.LEFT,0);}
    void image(Bitmap b,Rect source,float x,float y,float w,float ht,int a){
        fill(WHITE);ink.setAlpha(a);c.drawBitmap(b,source,new RectF(x,y,x+w,y+ht),ink);ink.setAlpha(255);
    }
    Bitmap bitmap(String name,int sample)throws IOException{
        BitmapFactory.Options opts=new BitmapFactory.Options();opts.inSampleSize=sample;opts.inScaled=false;
        try(InputStream f=h.getAssets().open(name)){
            Bitmap b=BitmapFactory.decodeStream(f,null,opts);if(b==null)throw new IOException("Missing image");return b;
        }
    }
    void button(int id,String name,float x,float y,float w,float ht,int bg,int color){
        float r=Math.min(16,ht*.46f);
        rect(x,y,w,ht,r,pressed(id)?mix(bg,color,.18f):bg);
        type(name,x+w/2,y+ht/2,Math.min(18,ht*.39f),medium,color,Paint.Align.CENTER,w-16);
        hit(id,name,x,y,w,ht);
    }
    static final class Hit {int id;String name;final RectF rect=new RectF();}
    void hit(int id,String name,float x,float y,float w,float ht){
        if(id<=0||zoneCount>420)throw new IllegalArgumentException("Invalid control");
        if(zones.size()<=zoneCount)zones.add(new Hit());
        Hit b=zones.get(zoneCount++);b.id=id;b.name=name;b.rect.set(x,y,x+w,y+ht);
    }
    Hit find(int id){if(id<=0)return null;for(int i=zoneCount-1;i>=0;i--)if(zones.get(i).id==id)return zones.get(i);return null;}
    int locate(int x,int y){
        for(int i=zoneCount-1;i>=0;i--){Hit b=zones.get(i);if(b.rect.contains(x,y))return b.id;}
        return 0;
    }
    boolean pressed(int code){for(int i=0;i<32;i++)if(held[i]&&owner[i]==code)return true;return false;}
    void release(){
        boolean used=false;
        for(int i=0;i<32;i++)if(held[i]){held[i]=false;owner[i]=-1;used=true;}
        if(used)dispatch(NuScene.CANCEL,0,0,0,0,0,0,0);
    }
    float lastSpan;
    boolean zoom;
    @Override public boolean onTouchEvent(MotionEvent e){
        if(!h.live||h.failed)return false;
        int kind=e.getActionMasked(),index=e.getActionIndex();
        if(kind==MotionEvent.ACTION_CANCEL){release();return true;}
        boolean move=kind==MotionEvent.ACTION_MOVE;
        boolean down=kind==MotionEvent.ACTION_DOWN||kind==MotionEvent.ACTION_POINTER_DOWN;
        boolean up=kind==MotionEvent.ACTION_UP||kind==MotionEvent.ACTION_POINTER_UP;
        if(!move&&!down&&!up)return true;
        if(kind==MotionEvent.ACTION_DOWN){release();zoom=false;lastSpan=0;}
        if(acceptZoom()&&e.getPointerCount()>=2){
            float len=(float)Math.hypot(e.getX(0)-e.getX(1),e.getY(0)-e.getY(1));
            if(!zoom){zoom=true;release();}
            if(!up&&lastSpan>0&&move){
                int amount=Math.round((len-lastSpan)/scale);
                if(amount!=0)dispatch(NuScene.ZOOM,0,(int)((e.getX(0)+e.getX(1)-2*ox)/(2*scale)),(int)((e.getY(0)+e.getY(1)-2*oy)/(2*scale)),0,0,0,amount);
            }
            lastSpan=len;return true;
        }
        if(zoom)return true;
        for(int k=move?0:index;k<(move?e.getPointerCount():index+1);k++){
            int ptr=e.getPointerId(k);if(ptr<0||ptr>=32)continue;
            int x=Math.round((e.getX(k)-ox)/scale),y=Math.round((e.getY(k)-oy)/scale);
            int power=Math.min(127,Math.max(1,(int)(e.getPressure(k)*100)));
            int current=adjust(locate(x,y),x,y);
            if(down){held[ptr]=true;owner[ptr]=current;startX[ptr]=x;startY[ptr]=y;}
            if(!held[ptr])continue;
            int code=owner[ptr];
            dispatch(down?NuScene.DOWN:move?NuScene.MOVE:NuScene.UP,code,x,y,ptr,0,power,current);
            if(up){
                held[ptr]=false;owner[ptr]=-1;
                if(current==code&&Math.abs(startX[ptr]-x)+Math.abs(startY[ptr]-y)<28)
                    dispatch(NuScene.TAP,code,x,y,ptr,0,power,current);
            }
        }
        return true;
    }
    boolean acceptZoom(){return false;}
    @Override public AccessibilityNodeProvider getAccessibilityNodeProvider(){return access;}
    final AccessibilityNodeProvider access=new AccessibilityNodeProvider(){
        @Override public AccessibilityNodeInfo createAccessibilityNodeInfo(int id){
            if(id==View.NO_ID){
                AccessibilityNodeInfo n=AccessibilityNodeInfo.obtain(Stage.this);onInitializeAccessibilityNodeInfo(n);
                for(int i=0;i<zoneCount;i++)n.addChild(Stage.this,zones.get(i).id);return n;
            }
            Hit zone=find(id);if(zone==null)return null;
            AccessibilityNodeInfo n=AccessibilityNodeInfo.obtain();
            n.setSource(Stage.this,id);n.setParent(Stage.this);n.setPackageName(h.getPackageName());
            n.setClassName("android.widget.Button");n.setContentDescription(zone.name);
            n.setEnabled(true);n.setFocusable(true);n.setClickable(true);n.setVisibleToUser(isShown());
            RectF b=zone.rect;Rect bounds=new Rect(Math.round(ox+scale*b.left),Math.round(oy+scale*b.top),
                Math.round(ox+scale*b.right),Math.round(oy+scale*b.bottom));n.setBoundsInParent(bounds);
            int[] p=new int[2];getLocationOnScreen(p);bounds.offset(p[0],p[1]);n.setBoundsInScreen(bounds);
            n.setAccessibilityFocused(focused==id);
            n.addAction(focused==id?AccessibilityNodeInfo.ACTION_CLEAR_ACCESSIBILITY_FOCUS:AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS);
            n.addAction(AccessibilityNodeInfo.ACTION_CLICK);return n;
        }
        @Override public boolean performAction(int id,int action,Bundle args){
            if(id==View.NO_ID)return Stage.this.performAccessibilityAction(action,args);
            if(find(id)==null)return false;
            if(action==AccessibilityNodeInfo.ACTION_CLICK){press(id);return true;}
            if(action==AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS){focused=id;notifyZone(id,AccessibilityEvent.TYPE_VIEW_ACCESSIBILITY_FOCUSED);invalidate();return true;}
            if(action==AccessibilityNodeInfo.ACTION_CLEAR_ACCESSIBILITY_FOCUS){focused=-1;notifyZone(id,AccessibilityEvent.TYPE_VIEW_ACCESSIBILITY_FOCUS_CLEARED);invalidate();return true;}
            return false;
        }
    };
    void notifyZone(int id,int kind){
        if(getParent()==null||id<=0||!h.getSystemService(AccessibilityManager.class).isEnabled())return;
        AccessibilityEvent e=AccessibilityEvent.obtain(kind);e.setPackageName(h.getPackageName());
        e.setClassName("android.widget.Button");e.setSource(this,id);Hit z=find(id);if(z!=null)e.setContentDescription(z.name);
        getParent().requestSendAccessibilityEvent(this,e);
    }
    @Override public boolean dispatchHoverEvent(MotionEvent e){
        if(!h.getSystemService(AccessibilityManager.class).isTouchExplorationEnabled())return super.dispatchHoverEvent(e);
        int target=e.getAction()==MotionEvent.ACTION_HOVER_EXIT?-1:locate(Math.round((e.getX()-ox)/scale),Math.round((e.getY()-oy)/scale));
        if(target!=hover){notifyZone(hover,AccessibilityEvent.TYPE_VIEW_HOVER_EXIT);hover=target;notifyZone(hover,AccessibilityEvent.TYPE_VIEW_HOVER_ENTER);}
        return true;
    }
}
