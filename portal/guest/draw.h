// SPDX-License-Identifier: GPL-3.0-or-later
// Scale-independent UI is rendered inside Linux to its own framebuffer.
#include <ft2build.h>
#include FT_FREETYPE_H
#include <linux/fb.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <math.h>

enum {W=512, H=1024, REG, SEMI, BOLD, MONO, NU};
typedef uint32_t Ink;
static const Ink colours[]={0xfcfcfd,0x9fe5ca,0x92c9ff,0xd3b1ff,0xffb7bf,0xffcf80,0xd6ed88};
static const char *names[]={"White","Mint","Sky","Lilac","Rose","Amber","Lime"};
static const Ink black=0, white=0xffffff, paper=0x141416, raised=0x212124, edge=0x303034, grey=0xababb3, dim=0x94949d, red=0xff9696;
static Ink ink=0xfcfcfd, ui=0xfcfcfd;
static Ink *vram,canvas[W*H];
static int vh=H,round_ui;
static FT_Library ft;
static FT_Face faces[5];
typedef struct { uint32_t cp; int size,style,w,h,left,top,step; uint8_t *alpha; } Letter;
static Letter cache[2048];
static int smaller(int a,int b){return a<b?a:b;}
static int bigger(int a,int b){return a>b?a:b;}
static int clamp(int x,int a,int b){return x<a?a:x>b?b:x;}
static Ink mix(Ink a,Ink b,int k){
    if(k<=0)return a;
    if(k>=255)return b;
    return (((((a&0xff00ff)*(256-k)+(b&0xff00ff)*k)>>8)&0xff00ff)|
            ((((a&0xff00)*(256-k)+(b&0xff00)*k)>>8)&0xff00));
}
static void px(int x,int y,Ink c,int a){
    if((unsigned)x<W&&(unsigned)y<(unsigned)vh){
        Ink *p=&canvas[y*W+x];*p=mix(*p,c,a);
    }
}
static void row(int x,int y,int w,Ink c){
    int end=smaller(W,x+w);
    if((unsigned)y>=(unsigned)vh||x>=end||end<1)return;
    for(int i=bigger(0,x);i<end;i++)canvas[y*W+i]=c;
}
static void box(int x,int y,int w,int h,Ink c){
    int end=smaller(y+h,vh);
    for(int i=bigger(0,y);i<end;i++)row(x,i,w,c);
}
static void rounded(int x,int y,int w,int h,int r,Ink c){
    r=smaller(smaller(w,h)/2,r);
    if(w<=0||h<=0)return;
    box(x,y+r,w,h-2*r,c);
    for(int i=0;i<r;i++){
        float side=(float)r-i-.5f;
        float offset=r-sqrtf(r*r-side*side);
        int start=(int)offset;
        int a=255-(int)((offset-start)*255.f);
        for(int j=0;j<2;j++){
            int t=y+(j?h-1-i:i);
            row(x+start+1,t,w-2*start-2,c);
            px(x+start,t,c,a);px(x+w-start-1,t,c,a);
        }
    }
}
static void pill(int x,int y,int w,int h,Ink c){rounded(x,y,w,h,h/2,c);}
static void dot(int x,int y,int r,Ink c){rounded(x-r,y-r,2*r,2*r,r,c);}
static void ring(int x,int y,int r,int stroke,Ink c,Ink bg){dot(x,y,r,c);dot(x,y,r-stroke,bg);}
static void line(int x,int y,int a,int b,int width,Ink c){
    int dx=a-x,dy=b-y;
    float sq=dx*dx+dy*dy;
    if(!sq){dot(x,y,width/2,c);return;}
    int r=(width+2)/2;
    for(int j=smaller(y,b)-r;j<=bigger(y,b)+r;j++){
        for(int i=smaller(x,a)-r;i<=bigger(x,a)+r;i++){
            float u=i+.5f-x,v=j+.5f-y;
            float t=(u*dx+v*dy)/sq;t=t>1?1:t<0?0:t;u-=dx*t;v-=dy*t;
            if(u*u+v*v>r*r)continue;
            int k=(int)((.5f+.5f*width-sqrtf(u*u+v*v))*255);
            if(k>0)px(i,j,c,k);
        }
    }
}
static int display(void){
    struct fb_var_screeninfo v;
    struct fb_fix_screeninfo f;
    if(ioctl(3,FBIOGET_VSCREENINFO,&v)||ioctl(3,FBIOGET_FSCREENINFO,&f))return 0;
    if(v.xres!=W||v.yres!=H||v.bits_per_pixel!=32||f.line_length!=4*W||
       v.red.offset!=16||v.green.offset!=8||v.blue.offset!=0||f.smem_len<sizeof(canvas))return 0;
    vram=mmap(NULL,sizeof(canvas),PROT_READ|PROT_WRITE,MAP_SHARED,3,0);
    if(vram==MAP_FAILED||FT_Init_FreeType(&ft))return 0;
    const char *file[]={"NuRound-Regular.ttf","NuRound-SemiBold.ttf","NuRound-Bold.ttf","NuMono-Regular.ttf","NuRound-Regular.ttf"};
    for(int i=0;i<5;i++){
        char full[128];snprintf(full,sizeof(full),"/usr/share/nu/fonts/%s",file[i]);
        if(FT_New_Face(ft,full,0,&faces[i]))return 0;
    }
    close(3);
    return 1;
}
static void present(void){
    memcpy(vram,canvas,sizeof(canvas));
    fputs("NU:FRAME\n",stdout);
}
static uint32_t next(const char **s){
    const unsigned char *p=(const unsigned char *)*s;
    uint32_t cp=*p++;
    if(!cp)return 0;
    if(cp>=128){
        int count=cp>=240?3:cp>=224?2:cp>=194?1:0;
        uint32_t min=count==3?65536:count==2?2048:128;
        cp&=(1u<<(6-count))-1;
        for(int i=0;i<count;i++){
            if(!*p||(*p&0xc0)!=128){*s=(const char *)p;return 0xfffd;}
            cp=(cp<<6)|(*p++&63);
        }
        if(!count||cp<min||cp>0x10ffff||(cp>=0xd800&&cp<0xe000))cp=0xfffd;
    }
    *s=(const char *)p;return cp;
}
static Letter *letter(int style,int size,uint32_t cp){
    if(!round_ui&&style>=REG&&style<=BOLD)style=MONO;
    if(cp>=0xe000&&cp<0xe200){style=round_ui?NU:MONO;size=size*4/3;}
    if(cp<32||cp==127)cp=' ';
    if(cp>127&&style!=NU&&!FT_Get_Char_Index(faces[style-REG],cp))style=REG;
    unsigned idx=(cp*31u+size*41u+style*137u)%2048u;
    Letter *l=&cache[idx];
    if(l->cp==cp&&l->style==style&&l->size==size)return l;
    free(l->alpha);
    *l=(Letter){.cp=cp,.style=style,.size=size,.step=size/2};
    FT_Face f=faces[style-REG];
    if(FT_Set_Pixel_Sizes(f,0,size)||FT_Load_Char(f,cp,FT_LOAD_RENDER|FT_LOAD_NO_HINTING))return l;
    FT_GlyphSlot g=f->glyph;
    l->step=(g->advance.x+32)>>6;l->left=g->bitmap_left;l->top=g->bitmap_top;
    l->w=g->bitmap.width;l->h=g->bitmap.rows;
    if(l->w>0&&l->h>0&&g->bitmap.pixel_mode==FT_PIXEL_MODE_GRAY){
        l->alpha=malloc((size_t)l->w*l->h);
        if(l->alpha)for(int j=0;j<l->h;j++)memcpy(l->alpha+j*l->w,g->bitmap.buffer+j*g->bitmap.pitch,l->w);
    }
    return l;
}
static void place(int x,int y,Letter *l,Ink c){
    if(!l->alpha)return;
    x+=l->left;y-=l->top;
    for(int j=0;j<l->h;j++)for(int i=0;i<l->w;i++){
        int k=l->alpha[j*l->w+i];
        if(k)px(x+i,y+j,c,k);
    }
}
static int measure(int style,int size,const char *s){
    int total=0;
    while(*s&&*s!='\n')total+=letter(style,size,next(&s))->step;
    return total;
}
static void label(int x,int y,int style,int size,Ink c,const char *s,int width){
    int end=x+width;
    while(*s&&*s!='\n'){
        Letter *l=letter(style,size,next(&s));
        if(x+l->step>end)break;
        place(x,y,l,c);x+=l->step;
    }
}
static void text(int x,int y,int style,int size,Ink c,const char *s){
    while(size>15&&measure(style,size,s)>W-x-8)size--;
    label(x,y,style,size,c,s,W-x);
}
static void center(int x,int y,int style,int size,Ink c,const char *s){text(x-measure(style,size,s)/2,y,style,size,c,s);}
static void right(int end,int y,int style,int size,Ink c,const char *s){text(end-measure(style,size,s),y,style,size,c,s);}
// Word wrapping for user text and monospace output. Mark only whole UTF-8 boundaries.
static int split(const char *s,int style,int size,int w,int words,int *breaks,int limit){
    const char *p=s,*start=p,*space=NULL;
    int x=0,n=1;breaks[0]=0;
    while(*p&&n<limit){
        const char *q=p;
        uint32_t cp=next(&p);
        int d=letter(style,size,cp)->step;
        if(cp=='\n'||(x+d>w&&q>start)){
            if(cp!='\n')p=words&&space&&space>start?space:q;
            start=p;space=NULL;x=0;breaks[n++]=(int)(p-s);
        }else{
            if(cp==' ')space=p;
            x+=d;
        }
    }
    return n;
}
static int para(int x,int y,int w,int count,int style,int size,int lineh,Ink c,const char *s){
    int br[72];int n=split(s,style,size,w,1,br,72);
    for(int i=0;i<smaller(n,count);i++){
        const char *p=s+br[i];int xx=x;
        while(*p&&*p!='\n'&&(i+1==n||p<s+br[i+1])){
            Letter *l=letter(style,size,next(&p));if(xx+l->step>x+w)break;
            place(xx,y,l,c);xx+=l->step;
        }
        y+=lineh;
    }
    return y;
}
static void frame(int x,int y,int w,int h,int r,Ink border,Ink fill){
    rounded(x,y,w,h,r,border);rounded(x+2,y+2,w-4,h-4,r-2,fill);
}
static void arrow(int x,int y,int dir,Ink c){
    line(x-5*dir,y-10,x+5*dir,y,3,c);line(x+5*dir,y,x-5*dir,y+10,3,c);
}
static void powerMark(int x,int y,Ink c,Ink bg){
    ring(x,y+2,14,3,c,bg);box(x-6,y-15,12,10,bg);pill(x-2,y-17,4,17,c);
}
static void grid(int x,int y,int r,Ink c){
    for(int i=-1;i<=1;i+=2)for(int j=-1;j<=1;j+=2)rounded(x+i*(r+2)-r,y+j*(r+2)-r,r*2,r*2,3,c);
}
