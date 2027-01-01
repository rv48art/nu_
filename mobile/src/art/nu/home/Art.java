// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.Context;
import android.view.View;
import android.graphics.*;

final class Art {
    static int blend(int base,int color,float t){
        return Color.rgb((int)(Color.red(base)*(1-t)+Color.red(color)*t),
            (int)(Color.green(base)*(1-t)+Color.green(color)*t),
            (int)(Color.blue(base)*(1-t)+Color.blue(color)*t));
    }
    static int alpha(int c,int a){return (c&0xffffff)|(a<<24);}
    static final class Icon extends View {
        final String name;
        final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
        final int dp;
        Canvas c;
        Icon(Context h,String name,int color,int dp){
            super(h);this.name=name;this.dp=dp;p.setColor(color);
            p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(1.65f);
            p.setStrokeCap(Paint.Cap.ROUND);p.setStrokeJoin(Paint.Join.ROUND);
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }
        void line(float... a){
            Path q=new Path();q.moveTo(a[0],a[1]);
            for(int i=2;i<a.length;i+=2)q.lineTo(a[i],a[i+1]);
            c.drawPath(q,p);
        }
        void dot(float x,float y,float r){p.setStyle(Paint.Style.FILL);c.drawCircle(x,y,r,p);p.setStyle(Paint.Style.STROKE);}
        void rect(float l,float t,float r,float b,float a){c.drawRoundRect(l,t,r,b,a,a,p);}
        void spark(float x,float y,float r){
            Path star=new Path();
            star.moveTo(x,y-r);
            star.quadTo(x+.09f*r,y-.09f*r,x+r,y);
            star.quadTo(x+.09f*r,y+.09f*r,x,y+r);
            star.quadTo(x-.09f*r,y+.09f*r,x-r,y);
            star.quadTo(x-.09f*r,y-.09f*r,x,y-r);
            p.setStyle(Paint.Style.FILL);c.drawPath(star,p);p.setStyle(Paint.Style.STROKE);
        }
        protected void onDraw(Canvas canvas){
            c=canvas;c.save();
            float size=Math.min(Math.min(getWidth(),getHeight()),dp*getResources().getDisplayMetrics().density);
            c.translate(getWidth()*.5f,getHeight()*.5f);c.scale(size/24f,size/24f);c.translate(-12,-12);
            switch(name){
                case "Globe":
                    c.drawCircle(12,12,9.3f,p);c.drawOval(7.7f,2.7f,16.3f,21.3f,p);
                    line(3.8f,8.5f,20.2f,8.5f);line(3.8f,15.5f,20.2f,15.5f);break;
                case "Mic":rect(8.5f,2,15.5f,14,4);c.drawArc(5,4,19,18,0,180,false,p);line(12,18,12,22);line(8,22,16,22);break;
                case "Speak":line(3,9,7,9,12,5,12,19,7,15,3,15,3,9);c.drawArc(9,7,19,17,-49,98,false,p);c.drawArc(6,4,22,20,-45,90,false,p);break;
                case "Bluetooth":line(5,6,17,17,11,22,11,2,17,7,5,18);break;
                case "Book":line(12,6,7,4,2,4,2,18,7,18,12,20,17,18,22,18,22,4,17,4,12,6,12,20);break;
                case "Translate":line(3,6,15,6);line(8,3,8,6);line(12,6,10,11,7,14,3,16);line(5,9,9,13,12,14);line(12,21,17,10,22,21);line(14,17,20,17);break;
                case "Previous":line(18,5,7,12,18,19,18,5);line(5,5,5,19);break;
                case "NextTrack":line(6,5,17,12,6,19,6,5);line(19,5,19,19);break;
                case "Pause":line(8,5,8,19);line(16,5,16,19);break;
                case "Volt":line(13,2,4,14,11,14,10,22,20,10,13,10,13,2);break;
                case "auku_":spark(10,13,10);spark(19.2f,4.7f,4.1f);break;
                case "Mono":
                    Path b=new Path();b.moveTo(6,18);b.cubicTo(-1,13,2,3,12,3);
                    b.cubicTo(25,3,25,20,12,20);b.lineTo(9,19.5f);b.lineTo(4,21);b.close();
                    c.drawPath(b,p);line(7,14,7,9,12,13,17,9,17,14);break;
                case "Shamwui":
                    for(int i=0;i<7;i++){int r=new int[]{2,5,9,4,7,5,1}[i];line(3+i*3,12-r,3+i*3,12+r);}break;
                case "Studio":line(7,7,2,12,7,17);line(17,7,22,12,17,17);line(14,4,10,20);break;
                case "Games":
                    Path g=new Path();g.moveTo(7,6);g.lineTo(17,6);
                    g.cubicTo(21,6,22,13,22,17);g.cubicTo(22,21,19,21,16,16);
                    g.lineTo(8,16);g.cubicTo(5,21,2,21,2,17);g.cubicTo(2,13,3,6,7,6);
                    c.drawPath(g,p);line(6,11,10,11);line(8,9,8,13);dot(15,12,1.05f);dot(18,10,1.05f);break;
                case "Apps":for(int i=0;i<9;i++)dot(5+7*(i%3),5+7*(i/3),1.68f);break;
                case "Switch":line(3,8,20,8,16,4);line(21,16,4,16,8,20);break;
                case "Settings":
                    line(3,6,12,6);line(18,6,21,6);c.drawCircle(15,6,2.4f,p);
                    line(3,12,6,12);line(12,12,21,12);c.drawCircle(9,12,2.4f,p);
                    line(3,18,12,18);line(18,18,21,18);c.drawCircle(15,18,2.4f,p);break;
                case "Home":line(2,11,12,3,22,11);line(5,9,5,21,10,21,10,15,14,15,14,21,19,21,19,9);break;
                case "Back":line(10,5,3,12,10,19);line(3,12,21,12);break;
                case "Up":line(5,10,12,3,19,10);line(12,3,12,21);break;
                case "Next":line(9,6,15,12,9,18);break;
                case "Arrow":line(14,5,21,12,14,19);line(3,12,21,12);break;
                case "External":line(6,18,18,6);line(6,6,18,6,18,18);break;
                case "Plus":line(12,4,12,20);line(4,12,20,12);break;
                case "Search":c.drawCircle(10,10,7,p);line(15,15,21,21);break;
                case "Check":line(3,12,9,18,21,5);break;
                case "Learn":
                    line(5,5,18,12,5,19,5,5);
                    for(int[] at:new int[][]{{5,5},{18,12},{5,19}})dot(at[0],at[1],3);break;
                case "Symbols":c.drawCircle(7,7,4,p);rect(14,3,21,10,1);line(3,20,7,13,11,20,3,20);line(14,17,21,17);line(17.5f,13.5f,17.5f,20.5f);break;
                case "Play":line(6,4,20,12,6,20,6,4);break;
                case "Stop":p.setStyle(Paint.Style.FILL);rect(5,5,19,19,2);p.setStyle(Paint.Style.STROKE);break;
                case "Shield":line(12,2,21,6,20,15,17,19,12,22,7,19,4,15,3,6,12,2);line(8,12,11,15,16,9);break;
                case "Sun":
                    c.drawCircle(12,12,4.5f,p);
                    for(int i=0;i<8;i++){line(12,2,12,4);c.rotate(45,12,12);}break;
                case "Folder":line(3,5,10,5,12,8,21,8,21,20,3,20,3,5);line(3,11,21,11);break;
                case "Save":line(12,3,12,16);line(6,10,12,16,18,10);line(4,16,4,21,20,21,20,16);break;
                case "Delete":line(4,6,20,6);line(9,6,9,3,15,3,15,6);line(6,7,7,21,17,21,18,7);line(10,10,10,17);line(14,10,14,17);break;
                case "More":for(int i=0;i<3;i++)dot(5+7*i,12,1.55f);break;
                case "Close":line(5,5,19,19);line(5,19,19,5);break;
                default:c.drawCircle(12,12,9,p);line(12,11,12,16);dot(12,8,1.05f);
            }
            c.restore();c=null;
        }
    }
}
