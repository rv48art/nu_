// SPDX-License-Identifier: GPL-3.0-or-later
// Window controls, launcher, system information and guest shutdown.
enum Action { NONE, OPEN, BACK, EXIT, TILE, SHUT, SET_INK, SET_UI, FAMILY, SIZE, INPUT, SUBMIT, STOP, READ, CHOOSE, QUICK, KEYPAD, AGAIN, SAVE, SHOW, TOGGLE, SCROLL, CURSOR, DRAFT, SAMPLE, COPY_PROGRAM, ASK_LINK, HISTORY, EDIT, NEXT, PREV, FETCH, AUDIT };
typedef struct {int x,y,w,h,act,id;} Hit;
static Hit hits[96];
static int n_hits;
static void hit(int x,int y,int w,int h,int act,int id){
    if(n_hits<96)hits[n_hits++]=(Hit){x,y,w,h,act,id};
}
static void button(int x,int y,int w,int h,const char *s,int primary,int act,int id){
    Ink base=primary?ui:raised;
    pill(x,y,w,h,base);
    int size=20;while(size>15&&measure(SEMI,size,s)>w-18)size--;
    center(x+w/2,y+h/2+size/3,SEMI,size,primary?black:ink,s);
    hit(x,y,w,h,act,id);
}
static void header(const char *s){
    arrow(40,54,-1,ink);hit(0,8,84,86,BACK,0);
    text(80,65,SEMI,31,ink,s);
    grid(455,53,5,ui);hit(410,10,102,84,OPEN,APPS);
    row(28,103,W-56,edge);
}
static void navigation(void){
    int y=vh-46;
    row(28,y-38,W-56,edge);
    arrow(84,y,-1,grey);hit(0,y-35,164,77,BACK,0);
    ring(256,y,15,3,ui,black);hit(164,y-35,184,77,OPEN,HOME);
    if(app==APPS){powerMark(428,y,grey,black);hit(348,y-35,164,77,OPEN,PORTAL);}
    else{grid(428,y,5,grey);hit(348,y-35,164,77,OPEN,APPS);}
}
static void icon(int id,int x,int y){
    Ink c=ink,bg=paper;
    switch(id){
    case TERM:bg=0x1b2625;c=0x9fe5ca;break;
    case STUDIO:bg=ui;c=black;break;
    case FILES:bg=0x162338;c=0x9cc8ff;break;
    case NOTES:bg=0x302a1a;c=0xffdb82;break;
    case CALC:bg=0x322224;c=0xffabb9;break;
    case SYSTEM:bg=0x222326;c=0xdedee3;break;
    case STYLE:bg=0x281e35;c=0xd3b1ff;break;
    case ASK:bg=white;c=black;break;
    case WEB:bg=0x112f40;c=0x81dfff;break;
    case GUARD:bg=0x122f22;c=0x82e9aa;break;
    case OIDAR:bg=0x382137;c=0xffa4da;break;
    case PORTAL:bg=0x151515;c=white;break;
    }
    rounded(x-42,y-42,84,84,24,bg);
    switch(id){
    case TERM:
        line(x-19,y-13,x-6,y,5,c);line(x-6,y,x-19,y+13,5,c);
        pill(x,y+11,21,5,c);break;
    case STUDIO:center(x,y+9,BOLD,29,c,"nu_");break;
    case FILES:
        rounded(x-23,y-17,23,20,5,0x5987c4);rounded(x-23,y-12,46,26,6,0x5987c4);
        rounded(x-23,y-8,46,26,6,c);break;
    case NOTES:
        rounded(x-17,y-21,34,42,6,c);
        for(int i=0;i<3;i++)pill(x-10,y-9+i*8,i==2?13:20,3,bg);
        break;
    case CALC:
        pill(x-21,y-13,17,4,c);pill(x-15,y-19,4,16,c);pill(x+5,y-13,16,4,c);
        line(x-18,y+6,x-7,y+17,4,c);line(x-18,y+17,x-7,y+6,4,c);
        pill(x+5,y+5,16,4,c);pill(x+5,y+14,16,4,c);break;
    case SYSTEM:
        for(int i=-1;i<=1;i++){
            pill(x-22,y+i*11-2,44,4,c);pill(x+i*11-2,y-22,4,44,c);
        }
        frame(x-17,y-17,34,34,7,c,bg);rounded(x-9,y-9,18,18,3,c);break;
    case STYLE:
        dot(x-10,y-6,13,0xffbb95);dot(x+10,y-6,13,0x92c9ff);dot(x,y+10,13,0xd3b1ff);dot(x,y,5,white);break;
    case ASK:rounded(x-21,y-16,42,30,14,black);line(x-11,y+10,x-12,y+18,5,black);line(x-12,y+18,x-3,y+11,5,black);
        dot(x-6,y,3,white);dot(x+6,y,3,white);break;
    case WEB:
        ring(x,y,23,3,c,bg);line(x-22,y,x+22,y,3,c);
        for(int d=-1;d<=1;d+=2){
            line(x,y-22,x+d*10,y-8,3,c);line(x+d*10,y-8,x+d*10,y+8,3,c);
            line(x+d*10,y+8,x,y+22,3,c);
        }break;
    case GUARD:
        for(int d=-1;d<=1;d+=2){
            line(x,y-23,x+d*19,y-15,4,c);line(x+d*19,y-15,x+d*17,y+9,4,c);
            line(x+d*17,y+9,x,y+24,4,c);
        }line(x-9,y,x-3,y+6,3,c);line(x-3,y+6,x+9,y-7,3,c);break;
    case OIDAR:
        for(int i=-2;i<=2;i++){int h=i?abs(i)==1?29:14:47;pill(x+i*10-3,y-h/2,6,h,c);}
        break;
    case PORTAL:
        frame(x-42,y-42,84,84,24,edge,bg);
        frame(x-17,y-23,34,46,14,c,bg);dot(x,y,7,c);break;
    }
}
static void tile(int id,int x,int y){
    icon(id,x,y);
    int size=text_scale?21:19;
    while(size>16&&measure(SEMI,size,titles[id])>148)size--;
    center(x,y+76,SEMI,size,ink,titles[id]);
    hit(x-77,y-55,154,149,TILE,id);
}
static void home(void){
    text(32,66,BOLD,36,ink,"nu_");
    pill(333,23,151,64,paper);
    frame(353,41,20,28,8,ui,paper);dot(363,55,4,ui);
    text(388,62,SEMI,22,ink,"Portal");hit(328,15,166,83,OPEN,PORTAL);
    text(30,209,REG,82,ink,clock_text);
    text(36,253,REG,24,grey,date_text);
    for(int i=0;i<3;i++)if(pinned[i])tile(pinned[i],96+160*i,vh-290);
    int y=vh-141;
    pill(24,y,310,92,ui);
    rounded(52,y+31,34,27,13,black);line(61,y+55,60,y+62,4,black);line(60,y+62,70,y+56,4,black);
    dot(63,y+45,2,ui);dot(75,y+45,2,ui);
    text(112,y+55,SEMI,27,black,"Ask auku_");hit(16,y-8,326,108,OPEN,ASK);
    pill(350,y,138,92,raised);grid(418,y+33,6,ink);center(418,y+71,SEMI,18,ink,"Apps");
    hit(343,y-8,162,108,OPEN,APPS);
}
static void apps(void){
    text(30,74,SEMI,41,ink,"Apps");
    button(173,24,168,67,"Phone apps",1,OPEN,PHONE);
    button(350,24,136,67,"Games",0,OPEN,GAMES);
    text(32,119,REG,20,grey,"Hold an icon to pin or unpin it.");
    int start=210,step=201;
    for(int j=0;j<12;j++){
        int i=j<9?j+1:WEB+j-9;
        int x=96+160*(j%3),y=start+step*(j/3);
        tile(i,x,y);
        if(is_pin(i)>=0)ring(x+36,y-36,10,3,black,ui);
    }
    navigation();
}
static void swatches(int x,int y,int which,int selected){
    for(int i=0;i<7;i++){
        int cx=x+i*65;
        dot(cx,y,23,colours[i]);
        if(i==selected){
            ring(cx,y,29,2,colours[i],black);dot(cx,y,23,colours[i]);
            line(cx-9,y,cx-3,y+6,3,black);line(cx-3,y+6,cx+10,y-7,3,black);
        }
        hit(cx-32,y-34,64,68,which,i);
    }
}
static void appearance(void){
    header("Appearance");
    frame(28,139,456,225,28,edge,black);
    text(50,189,SEMI,22,grey,"Interface font");
    text(50,245,REG,32,ink,"nu_  0O  1lI  { }");
    button(46,275,202,66,"nu_ Mono",!round_ui,FAMILY,0);
    button(261,275,205,66,"nu_ Round",round_ui,FAMILY,1);
    text(33,434,SEMI,24,ink,"Text");right(476,433,REG,20,grey,names[theme_text]);
    swatches(61,496,SET_INK,theme_text);
    text(33,606,SEMI,24,ink,"Controls");right(476,605,REG,20,grey,names[theme_ui]);
    swatches(61,668,SET_UI,theme_ui);
    text(33,780,SEMI,24,ink,"Reading size");
    button(28,812,217,68,"Standard",!text_scale,SIZE,0);
    button(263,812,221,68,"Large",text_scale,SIZE,1);
    navigation();
}
static void detail(int y,const char *key,const char *value){
    text(33,y,REG,20,grey,key);
    right(477,y,SEMI,20,ink,value);
}
static void stat_bar(int y,const char *title,unsigned current,unsigned total){
    char label[80];snprintf(label,sizeof(label),"%u / %u MiB",current,total);
    if(current==0)snprintf(label,sizeof(label),"<1 / %u MiB",total);
    detail(y,title,label);
    pill(32,y+23,448,11,raised);
    int width=total?(int)((uint64_t)current*448/total):0;
    if(width>0)pill(32,y+23,bigger(11,width),11,ui);
}
static void system_view(void){
    header("System");
    struct sysinfo info={0};
    struct statvfs disk={0};
    sysinfo(&info);statvfs("/home",&disk);
    char temp[100];
    text(30,186,BOLD,45,ink,"nu_ OS");
    text(32,232,REG,22,grey,"Portal Linux   /   0.2.2");
    row(32,272,448,edge);
    detail(325,"Kernel",kernel.release);
    detail(389,"Architecture",kernel.machine);
    snprintf(temp,sizeof(temp),"nu   /   UID %u",getuid());detail(453,"User",temp);
    unsigned long t=info.uptime;
    snprintf(temp,sizeof(temp),"%luh %02lum %02lus",t/3600,t/60%60,t%60);detail(517,"Uptime",temp);
    snprintf(temp,sizeof(temp),"%u",boot_count);detail(581,"Sessions",temp);
    unsigned mem=info.totalram*(uint64_t)info.mem_unit>>20,free_mem=info.freeram*(uint64_t)info.mem_unit>>20;
    stat_bar(666,"Memory in use",mem-free_mem,mem);
    stat_bar(776,"Home disk · ext4",(disk.f_blocks-disk.f_bfree)*disk.f_frsize>>20,disk.f_blocks*disk.f_frsize>>20);
    center(256,887,REG,19,grey,access("/sys/class/net/eth0",F_OK)?"Network adapter unavailable":"Virtual Ethernet   ·   IPv4");
    navigation();
}
static int close_error;
static void leave_view(void){
    header("nu_ Portal");
    frame(192,190,128,172,49,ui,black);dot(256,276,24,ui);
    center(256,466,SEMI,34,ink,"Return to Android?");
    para(38,524,438,5,REG,23,34,close_error?red:grey,close_error?
        "There is a problem saving your files. Stay in Linux to free space, then try again.":job?
        "A command is running. Returning will stop it, save your work and shut Linux down.":
        "Your notes and code will stay on this device. Linux will shut down. Open nu_ Portal to resume with a fresh boot.");
    button(28,724,456,79,job?"Stop and return":"Return to Android",1,SHUT,0);
    button(28,825,456,74,"Stay in Linux",0,BACK,0);
    navigation();
}
static int leave(int confirmed){
    char out[64];
    if(!event(LIB "Portal.nub",confirmed?"i1":"i0",save_all()?"i1":"i0",job?"i1":"i0",out,sizeof(out))){
        message("Power controls unavailable");return 0;
    }
    if(!strcmp(out,"confirm"))return -1;
    if(!strcmp(out,"retry-save")){close_error=1;dirty=1;return 0;}
    if(!strcmp(out,"stop-work")){
        check_job(1);
        return leave(1);
    }
    if(!strcmp(out,"power-off")){
        ime(0);running=0;vh=H;
        memset(canvas,0,sizeof(canvas));
        center(256,480,SEMI,34,ink,"Closing Linux");
        center(256,533,REG,22,grey,"Saving your files");
        present();
        puts("NU:CLOSING");
        return 1;
    }
    message("Power request declined");return 0;
}
