// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.portal;

import android.graphics.*;
import android.text.InputType;
import android.view.*;
import android.view.inputmethod.*;
import java.nio.charset.StandardCharsets;

final class Panel extends View {
    private final Portal owner;
    private static final char[] HEX="0123456789abcdef".toCharArray();
    private final Paint brush=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
    private final Rect source=new Rect(0,0,512,1024);
    final RectF target=new RectF();
    private float downX,downY;
    private long downAt;
    private boolean sentHold,sliding;
    private final Runnable held=()->longTap();
    boolean hot,delayed,showing;
    int rows=1024;
    String boot="",failure;
    private final NuType fonts;

    private final RectF mark=new RectF();
    Panel(Portal owner){
        super(owner);this.owner=owner;fonts=NuType.get(owner);
        setBackgroundColor(Color.BLACK);
        setFocusable(true);setFocusableInTouchMode(true);setClickable(true);
        setImportantForAutofill(IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        setImportantForContentCapture(IMPORTANT_FOR_CONTENT_CAPTURE_NO_EXCLUDE_DESCENDANTS);
        setKeepScreenOn(false);
    }
    int usableWidth(){return Math.max(0,getWidth()-getPaddingLeft()-getPaddingRight());}
    int usableHeight(){return Math.max(0,getHeight()-getPaddingTop()-getPaddingBottom());}
    @Override protected void onSizeChanged(int w,int h,int oldw,int oldh){
        super.onSizeChanged(w,h,oldw,oldh);
        post(owner::viewport);
    }
    private void label(Canvas c,String s,float y,int size,boolean primary){
        brush.setTypeface(fonts.mono);
        brush.setTextSize(size);brush.setColor(primary?Color.WHITE:0xffb7b7bf);
        float width=brush.measureText(s);
        if(width>440f)brush.setTextSize(size*440f/width);
        brush.setTextAlign(Paint.Align.CENTER);
        c.drawText(s,256,y,brush);
        brush.setTextSize(size);
    }
    private void message(Canvas c,String msg,float y){
        String line="";
        brush.setTextSize(20);brush.setTypeface(fonts.mono);
        for(String word:msg.split(" ")){
            String add=line.isEmpty()?word:line+" "+word;
            if(brush.measureText(add)>427&&!line.isEmpty()){
                label(c,line,y,20,false);line=word;y+=30;
            }else line=add;
        }
        if(!line.isEmpty())label(c,line,y,20,false);
    }
    @Override protected void onDraw(Canvas c){
        c.drawColor(Color.BLACK);
        int w=usableWidth(),h=usableHeight();
        if(w==0||h==0||owner.machine==null)return;
        boolean guest=showing&&!hot;
        int viewRows=guest?rows:1024;
        float scale=Math.min(w/512f,h/(float)viewRows);
        float left=getPaddingLeft()+(w-512*scale)*.5f;
        float top=getPaddingTop()+(h-viewRows*scale)*.5f;
        target.set(left,top,left+512*scale,top+viewRows*scale);
        brush.setStyle(Paint.Style.FILL);brush.setColor(Color.WHITE);
        if(guest){
            source.bottom=rows;
            Bitmap frame=owner.machine.bitmap;
            synchronized(frame){c.drawBitmap(frame,source,target,brush);}
            return;
        }
        c.save();c.translate(left,top);c.scale(scale,scale);
        brush.setStrokeWidth(4);brush.setStyle(Paint.Style.STROKE);
        mark.set(198,267,314,437);c.drawRoundRect(mark,58,58,brush);
        brush.setStyle(Paint.Style.FILL);c.drawCircle(256,352,23,brush);
        label(c,"nu_ Portal",536,44,true);
        if(hot){
            label(c,"Linux paused",604,24,true);
            message(c,"Let the phone cool down. Your session will resume when the device is ready.",666);
            label(c,"Tap to return to Android",918,19,false);
        }else if(failure!=null){
            label(c,"Check your installation",605,23,true);
            message(c,failure,666);
            label(c,"Tap to retry  ·  Back to exit",918,19,false);
        }else{
            label(c,boot,601,23,false);
            if(delayed)label(c,"Still working  ·  Tap to go back",905,19,false);
            else label(c,"Linux   /   RISC-V 64",925,17,false);
        }
        c.restore();
    }
    int gx(float x){return Math.max(0,Math.min(511,Math.round((x-target.left)*512/target.width())));}
    int gy(float y){return Math.max(0,Math.min(rows-1,Math.round((y-target.top)*rows/target.height())));}
    private void longTap(){
        if(!sliding&&showing&&!hot&&owner.machine.ready&&!sentHold&&target.contains(downX,downY)){
            sentHold=true;
            performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
            owner.machine.post("L "+gx(downX)+" "+gy(downY));
        }
    }
    @Override public boolean performClick(){
        super.performClick();
        if(hot||failure!=null||(!showing&&delayed)){owner.displayControl();return true;}
        if(showing&&owner.machine.ready&&target.contains(downX,downY))owner.machine.post("T "+gx(downX)+" "+gy(downY));
        return true;
    }
    @Override public boolean onTouchEvent(MotionEvent e){
        switch(e.getActionMasked()){
            case MotionEvent.ACTION_DOWN:
                downX=e.getX();downY=e.getY();downAt=e.getEventTime();sentHold=false;sliding=false;
                removeCallbacks(held);
                if(showing&&!hot)postDelayed(held,ViewConfiguration.getLongPressTimeout());
                break;
            case MotionEvent.ACTION_MOVE:
                if(Math.abs(e.getY()-downY)>target.width()*.036f||Math.abs(e.getX()-downX)>target.width()*.05f){
                    sliding=true;removeCallbacks(held);
                }
                break;
            case MotionEvent.ACTION_POINTER_DOWN:
            case MotionEvent.ACTION_CANCEL:
                removeCallbacks(held);sentHold=true;break;
            case MotionEvent.ACTION_UP:
                removeCallbacks(held);
                if(sentHold)break;
                if(sliding){
                    int dy=gy(downY)-gy(e.getY());
                    if(showing&&!hot&&Math.abs(dy)>18)owner.machine.post("S "+Math.round(dy/28f)+" "+gy(downY));
                }else if(showing&&!hot&&e.getEventTime()-downAt>=ViewConfiguration.getLongPressTimeout())longTap();
                else performClick();
                break;
        }
        return true;
    }
    void input(CharSequence chars){
        if(!owner.machine.acceptsText||chars==null||hot)return;
        String s=chars.toString().replace("\r\n","\n").replace('\r','\n');
        if(s.isEmpty())return;
        if(s.equals("\n")){owner.machine.post("E");return;}
        if(s.length()>8192||s.getBytes(StandardCharsets.UTF_8).length>8192){
            owner.stage("Input full");return;
        }
        StringBuilder text=new StringBuilder(800);
        for(int p=0;p<s.length();){
            int cp=s.codePointAt(p);
            p+=Character.charCount(cp);
            if(cp==0||cp==127||(cp<32&&cp!=10&&cp!=9))continue;
            byte[] data=new String(Character.toChars(cp)).getBytes(StandardCharsets.UTF_8);
            for(byte b:data)text.append(HEX[(b&255)>>>4]).append(HEX[b&15]);
            if(text.length()>746){owner.machine.post("K "+text);text.setLength(0);}
        }
        if(text.length()>0)owner.machine.post("K "+text);
    }
    @Override public boolean onCheckIsTextEditor(){return owner.machine!=null&&owner.machine.acceptsText;}
    @Override public InputConnection onCreateInputConnection(EditorInfo out){
        if(!onCheckIsTextEditor())return null;
        final boolean multi=owner.machine.view.equals("STUDIO")||owner.machine.view.equals("NOTES");
        out.inputType=InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS|
            (multi?InputType.TYPE_TEXT_FLAG_MULTI_LINE:InputType.TYPE_TEXT_VARIATION_FILTER);
        out.imeOptions=EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING|EditorInfo.IME_FLAG_NO_EXTRACT_UI|
            EditorInfo.IME_FLAG_NO_FULLSCREEN|(multi?EditorInfo.IME_ACTION_NONE:EditorInfo.IME_ACTION_GO);
        out.initialSelStart=out.initialSelEnd=0;
        return new BaseInputConnection(this,false){
            private String composing="";
            @Override public boolean commitText(CharSequence text,int cursor){composing="";input(text);return true;}
            @Override public boolean setComposingText(CharSequence text,int cursor){
                composing=text==null?"":text.toString();
                if(composing.length()>8192)composing="";
                return true;
            }
            @Override public boolean finishComposingText(){
                if(!composing.isEmpty()){input(composing);composing="";}return true;
            }
            @Override public boolean deleteSurroundingText(int n,int after){
                if(!composing.isEmpty()){composing="";return true;}
                for(int i=0;i<Math.min(n,64);i++)owner.machine.post("D");
                return true;
            }
            @Override public boolean deleteSurroundingTextInCodePoints(int n,int after){return deleteSurroundingText(n,after);}
            @Override public boolean performEditorAction(int action){finishComposingText();owner.machine.post("E");return true;}
            @Override public boolean sendKeyEvent(KeyEvent key){return Panel.this.dispatchKeyEvent(key);}
        };
    }
    @Override public boolean onKeyDown(int code,KeyEvent e){
        if(code==KeyEvent.KEYCODE_BACK)return super.onKeyDown(code,e);
        if(code==KeyEvent.KEYCODE_ESCAPE){owner.onBackPressed();return true;}
        if(!owner.machine.acceptsText||hot)return super.onKeyDown(code,e);
        if(code==KeyEvent.KEYCODE_DEL)owner.machine.post("D");
        else if(code==KeyEvent.KEYCODE_ENTER||code==KeyEvent.KEYCODE_NUMPAD_ENTER)owner.machine.post("E");
        else if(code==KeyEvent.KEYCODE_DPAD_LEFT)owner.machine.post("<");
        else if(code==KeyEvent.KEYCODE_DPAD_RIGHT)owner.machine.post(">");
        else{
            int cp=e.getUnicodeChar();
            if(!Character.isValidCodePoint(cp)||cp<=0)return super.onKeyDown(code,e);
            input(new String(Character.toChars(cp)));
        }
        return true;
    }
}
