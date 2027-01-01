// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import android.content.Context;
import android.view.View;
import android.graphics.*;

/** Line drawings belong to the app. No platform-dependent emoji. */
final class Glyph extends View{
    final int k;final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
    final Path shape=new Path();
    Glyph(Context c,int kind){super(c);k=kind;p.setStrokeJoin(Paint.Join.ROUND);p.setStrokeCap(Paint.Cap.ROUND);}
    void line(Canvas c,float... xy){
        shape.reset();shape.moveTo(xy[0],xy[1]);
        for(int i=2;i<xy.length;i+=2)shape.lineTo(xy[i],xy[i+1]);
        c.drawPath(shape,p);
    }
    void ink(int colour,float width){p.setColor(colour);p.setStrokeWidth(width);p.setStyle(Paint.Style.STROKE);}
    void box(Canvas c,float l,float t,float r,float b,float corner,int bg,int stroke,float sw){
        p.setStyle(Paint.Style.FILL);p.setColor(bg);
        c.drawRoundRect(l,t,r,b,corner,corner,p);
        ink(stroke,sw);c.drawRoundRect(l,t,r,b,corner,corner,p);
    }
    protected void onDraw(Canvas c){
        super.onDraw(c);
        float scale=Math.min(getWidth()/(k==0?284f:32f),getHeight()/(k==0?144f:32f));
        c.translate(getWidth()*.5f,getHeight()*.5f);c.scale(scale,scale);
        if(k==0){
            c.translate(-142,-72);
            p.setStyle(Paint.Style.FILL);
            for(int i=-12;i<=12;i++)for(int j=-5;j<=5;j++){
                p.setColor(Color.argb(Math.max(0,84-4*Math.abs(i)-6*Math.abs(j)),220,220,220));
                c.drawCircle(142+11*i,72+11*j,0.8f,p);
            }
            c.save();c.rotate(-19,142,105);
            box(c,88,24,164,122,8,0xff121212,0xff777777,1.5f);
            ink(0xffc7c7c7,2);
            c.drawCircle(105,44,5,p);line(c,93,76,108,61,125,78,144,61);
            c.restore();
            c.save();c.rotate(19,142,105);
            box(c,120,24,196,122,8,0xff141414,0xff999999,1.6f);
            ink(0xffeaeaea,2.4f);
            for(int i=0;i<6;i++)line(c,166+i*4,63-(i%3)*6,166+i*4,70+(i%3)*5);
            c.restore();
            box(c,101,15,183,119,9,0xfffafafa,0xffffffff,1.2f);
            ink(0xff141414,3);
            line(c,121,58,162,58,151,47);
            line(c,163,75,122,75,133,86);
            ink(0xff7c7c7c,1.4f);line(c,113,28,133,28);
            ink(0xff090909,2);line(c,156,106,171,106);
            return;
        }
        c.translate(-16,-16);
        ink(0xffeeeeee,1.8f);
        if(k==1){
            c.drawRoundRect(4,5,28,27,4,4,p);
            c.drawCircle(11,12,2,p);line(c,5,22,12,16,16,20,22,14,28,21);
        }else if(k==2){
            int[] heights={3,7,12,5,9,3};
            for(int i=0;i<6;i++)line(c,5+i*4.4f,16-heights[i],5+i*4.4f,16+heights[i]);
        }else if(k==3){
            c.drawRoundRect(3,6,29,26,4,4,p);line(c,13,11,21,16,13,21,13,11);
        }else if(k==4){
            line(c,10,9,3,16,10,23);line(c,22,9,29,16,22,23);line(c,19,6,13,26);
        }else if(k==5){
            line(c,6,4,19,4,26,11,26,28,6,28,6,4);line(c,19,4,19,11,26,11);line(c,11,17,21,17);line(c,11,22,17,22);
        }else{
            line(c,3,9,13,9,16,12,29,12,29,26,3,26,3,9);line(c,9,19,21,19,17,15);
        }
    }
}
