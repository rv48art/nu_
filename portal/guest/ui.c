// SPDX-License-Identifier: GPL-3.0-or-later
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "draw.h"
#include "session.h"
#include "shell.h"

static void open_app(int id);
static void back(void);
#include "apps.h"

static void open_app(int id){
    if(id<0||id>=NAPP)return;
    const char *shelf=id==PHONE?"ALL":id==GAMES?"GAMES":id==MOBILE?"AUKU":id==GUARD_PHONE?"GUARD":id==OIDAR?"OIDAR":NULL;
    if(shelf){
        ime(0);
        if(!save_all()){message("Free disk space and save first");return;}
        printf("NU:SHELF %s\n",shelf);dirty=1;return;
    }
    if(id==HEADLINES){open_app(WEB);fetch(1);return;}
    if(id==PORTAL&&app!=PORTAL&&leave(0)!=-1)return;
    if(app!=id){
        ime(0);banner_until=0;
        if(!save_all())message("Could not save your changes");
        if(id==PORTAL){back_to=app;close_error=0;}
        else if(id!=VIEW&&id!=PROGRAMS&&app!=PROGRAMS&&id!=APPS&&id!=HOME&&app!=PORTAL)prev=app==APPS?APPS:HOME;
        app=id;app_opened(id);
        printf("NU:VIEW %s\n",tag[id]);
    }
    dirty=1;
}
static void back(void){
    if(focus){ime(0);return;}
    if(app==STUDIO&&show_output){show_output=0;dirty=1;return;}
    if(app==HOME){open_app(PORTAL);return;}
    open_app(app==PORTAL?back_to:app==VIEW?reader_from:app==PROGRAMS?STUDIO:app==APPS?HOME:prev);
}
static int viewport=H;
static void paint(void){
    n_hits=0;dirty=0;
    vh=focus?viewport:H;
    memset(canvas,0,sizeof(canvas));
    update_clock();
    switch(app){
        case HOME:home();break;
        case APPS:apps();break;
        case STYLE:appearance();break;
        case SYSTEM:system_view();break;
        case PORTAL:leave_view();break;
        default:app_draw();break;
    }
    if(banner_until>now_ms()){
        int size=19,w=clamp(measure(SEMI,size,banner)+52,206,485),y=vh-(app==HOME?220:151);
        pill((W-w)/2,y,w,57,white);center(W/2,y+36,SEMI,size,black,banner);
    }
    present();refresh=now_ms()+(app==SYSTEM||job?1000:12000);
}
static void action(Hit h,int x,int y,int hold){
    switch(h.act){
        case OPEN:open_app(h.id);break;
        case TILE:
            if(hold)toggle_pin(h.id);
            else open_app(h.id);
            break;
        case BACK:back();break;
        case SHUT:leave(1);break;
        case SET_INK:case SET_UI:case FAMILY:case SIZE:
            if(h.act==SET_INK)theme_text=h.id;
            else if(h.act==SET_UI)theme_ui=h.id;
            else if(h.act==FAMILY)round_ui=h.id;
            else text_scale=h.id;
            if(!settings())message("Could not save appearance");
            break;
        default:app_action(h,x,y,hold);break;
    }
    dirty=1;
}
static int hex(int ch){
    if(ch>='0'&&ch<='9')return ch-'0';
    if(ch>='a'&&ch<='f')return ch-'a'+10;
    if(ch>='A'&&ch<='F')return ch-'A'+10;
    return -1;
}
static void input(const char *s){
    int x,y;
    last_input=now_ms();
    if(!strcmp(s,"B"))back();
    else if(!strcmp(s,"H"))open_app(HOME);
    else if(!strcmp(s,"P"))open_app(PORTAL);
    else if(!strcmp(s,"Q"))leave(1);
    else if(sscanf(s,"V %4d",&x)==1){viewport=clamp(x,442,H);dirty=1;}
    else if(sscanf(s,"Z %5d",&x)==1){offset_mins=clamp(x,-840,840);have_zone=1;dirty=1;}
    else if((s[0]=='T'||s[0]=='L')&&sscanf(s+1," %4d %4d",&x,&y)==2){
        for(int i=n_hits-1;i>=0;i--){
            Hit h=hits[i];
            if(x>=h.x&&y>=h.y&&x<h.x+h.w&&y<h.y+h.h){action(h,x,y,*s=='L');break;}
        }
    }else if(sscanf(s,"S %4d %4d",&x,&y)==2)app_scroll(clamp(x,-80,80),y);
    else if(sscanf(s,"S %4d",&x)==1)app_scroll(clamp(x,-80,80),0);
    else if(!strcmp(s,"E")||!strcmp(s,"D")||!strcmp(s,"<")||!strcmp(s,">"))app_key(*s,NULL);
    else if(!strcmp(s,"I"))ime(0);
    else if(!strncmp(s,"K ",2)){
        char buf[600];int n=0;s+=2;
        while(s[0]&&s[1]&&n<599){
            int a=hex(*s++),b=hex(*s++);
            if(a<0||b<0)return;
            int c=a*16+b;
            if(c==10||c==9||c>=32)buf[n++]=(char)c;
        }
        if(*s||!n)return;
        buf[n]=0;
        const char *scan=buf;
        while(*scan)if(next(&scan)==0xfffd)return;
        app_key('K',buf);
    }
}
int main(void){
    setvbuf(stdout,NULL,_IONBF,0);
    if(!display()){puts("NU:ERROR Linux display");return 2;}
    puts("NU:DISPLAY");
    if(!session()){puts("NU:ERROR Linux session");return 2;}
    paint();
    puts("NU:VIEW HOME\nNU:READY");
    struct pollfd p={.fd=0,.events=POLLIN};
    char buf[1250];int at=0,bad=0;
    while(running){
        long long now=now_ms();
        if(banner_until&&now>=banner_until){dirty=1;banner_until=0;}
        if(now>=refresh&&(app==SYSTEM||app==HOME||job))dirty=1;
        if(last_input&&now-last_input>620){
            last_input=0;
            if(notes.touched||studio.touched){
                if(!save_all())message("Could not save · check disk space");
                else puts("NU:SAVED");
                dirty=1;
            }
        }
        if(job)check_job(0);
        if(dirty)paint();
        int delay=job?60:last_input?180:banner_until?330:app==SYSTEM?1000:app==HOME?3000:6000;
        int ret=poll(&p,1,delay);
        if(ret<0&&errno==EINTR)continue;
        if(ret<0||(ret>0&&!(p.revents&POLLIN)))return 3;
        if(ret>0){
            char chunk[1024];ssize_t n=read(0,chunk,sizeof(chunk));
            if(n<0&&errno==EINTR)continue;
            if(n<=0)return 3;
            for(int i=0;i<n&&running;i++){
                unsigned char c=chunk[i];
                if(c=='\n'){
                    buf[at]=0;if(!bad&&at)input(buf);bad=0;at=0;
                }else if(c!='\r'){
                    if(c<32||c>126||at>=(int)sizeof(buf)-1)bad=1;
                    else buf[at++]=c;
                }
            }
        }
    }
    munmap(vram,sizeof(canvas));
    return 42;
}
