// SPDX-License-Identifier: GPL-3.0-or-later
// UTF-8 editor used by Notes, the shell, Studio and the assistant.
static int rows[MAXRESULT+1],draw_first,draw_lines,draw_top,draw_left,draw_height,draw_style,draw_size,draw_last;
static int pad_x(int p){return p==MONO?42:40;}
static int base_y(void){return focus?vh-12:vh-103;}
static int locked(Editor *e){
    return e->locked||(e==&studio&&job)||(e==&term&&job==SHELL)||(e==&notes&&job==SHELL);
}
static int edit(Editor *e,int key,const char *s){
    if(!e||locked(e)){message("This text is read only");return 0;}
    int len=strlen(e->data);
    int single=e==&term||e==&ask||e==&web;
    int limit=single?510:MAXTEXT;
    if(key=='<'||key=='>'||key=='D'){
        int p=e->pos,dir=key=='>'?1:-1;
        do{p+=dir;}while(p>=0&&p<=len&&!at_boundary(e->data,p));
        if(p<0||p>len)return 0;
        if(key=='D'){
            memmove(e->data+p,e->data+e->pos,len-e->pos+1);
            e->touched=1;
        }
        e->pos=p;
    }else{
        if(key=='E')s="\n";
        if(!s)return 0;
        int n=strlen(s);
        if(n+len>limit){message(single?"Use a shorter request":"The editor accepts up to 8 KiB");return 0;}
        if(single&&strchr(s,'\n')){message("Use a single line");return 0;}
        memmove(e->data+e->pos+n,e->data+e->pos,len-e->pos+1);
        memcpy(e->data+e->pos,s,n);e->pos+=n;e->touched=1;
    }
    if(e==&studio)show_output=0;
    dirty=1;return 1;
}
static void single_entry(Editor *e,int y,const char *hint,int submit){
    int avail=347;int begin=0;
    const char *q=e->data;
    int width=0,style=app==TERM?MONO:REG,size=21;
    frame(26,y,372,72,29,focus?ui:edge,paper);
    int cursor=e->pos;
    while(q<e->data+cursor){
        width+=letter(style,size,next(&q))->step;
        while(width>=avail-18&&begin<cursor){
            const char *t=e->data+begin;
            width-=letter(style,size,next(&t))->step;begin=t-e->data;
        }
    }
    if(!*e->data&&!focus)text(52,y+44,REG,21,grey,hint);
    else label(48,y+44,style,size,ink,e->data+begin,avail-12);
    if(focus)box(48+width,y+21,2,30,ui);
    hit(26,y,372,72,INPUT,0);
    dot(450,y+36,36,ui);
    if(submit==STOP)rounded(439,y+25,22,22,4,black);
    else{
        line(450,y+50,450,y+22,4,black);line(438,y+34,450,y+22,4,black);line(450,y+22,462,y+34,4,black);
    }
    hit(410,y,81,72,submit,0);
}
static void multiline(Editor *e,const char *s,int top,int bottom,int style,int size,Ink color,int *scroll,int bottom_first){
    if(bottom-top<44)return;
    int lineh=(size*3+1)/2+1;
    int left=pad_x(style);
    int total=split(s,style,size,W-2*left-4,style!=MONO,rows,MAXRESULT+1);
    int count=bigger(1,(bottom-top-22)/lineh);
    int max=bigger(0,total-count),cursor=0;
    if(e)while(cursor+1<total&&rows[cursor+1]<=e->pos)cursor++;
    if(e&&focus&&e->scroll<0)*scroll=clamp(cursor-count+1,0,max);
    *scroll=clamp(*scroll,0,max);
    int first=bottom_first?max-*scroll:*scroll;
    if(e){
        draw_first=first;draw_lines=smaller(count,total-first);draw_top=top+11;draw_left=left;
        draw_height=lineh;draw_style=style;draw_size=size;draw_last=total;
        hit(25,top,462,bottom-top,CURSOR,0);
    }
    if(e&&!*s&&!focus)text(left,top+size+13,REG,22,dim,e==&notes?"Start writing here…":"Tap to write nu_ code");
    for(int i=first;i<total&&i<first+count;i++){
        int y=top+11+(i-first)*lineh+size,x=left;
        const char *p=s+rows[i],*end=i+1<total?s+rows[i+1]:NULL;
        Ink fg=app==STUDIO&&e&&*p=='#'?grey:color;
        while(*p&&*p!='\n'&&(!end||p<end)){
            if(e&&focus&&e->pos==p-s)box(x,y-size,2,size+6,ui);
            Letter *l=letter(style,size,next(&p));place(x,y,l,fg);x+=l->step;
        }
        if(e&&focus&&e->pos==p-s&&cursor==i)box(x,y-size,2,size+6,ui);
    }
    if(max){
        int h=bottom-top-15,bar=bigger(15,h*count/total);
        pill(478,top+7+(h-bar)*first/max,4,bar,grey);
    }
}
static void cursor_at(int x,int y){
    Editor *e=active();if(!e||locked(e)){message("Read only");return;}
    if(!draw_lines||draw_height<=0)return;
    int i=draw_first+clamp((y-draw_top)/draw_height,0,draw_lines-1);
    int to=draw_left;
    const char *p=e->data+rows[i],*end=i+1<draw_last?e->data+rows[i+1]:NULL;
    while(*p&&*p!='\n'&&(!end||p<end)){
        const char *q=p;int width=letter(draw_style,draw_size,next(&q))->step;
        if(to+width/2>x)break;
        to+=width;p=q;
    }
    e->pos=p-e->data;e->scroll=-1;
    if(e==&studio)show_output=0;
    ime(1);
}
static void tools_row(int y,int writing){
    button(28,y,95,54,"Left",0,EDIT,'<');button(133,y,95,54,"Right",0,EDIT,'>');
    if(writing)button(238,y,120,54,"New line",0,EDIT,'E');
    else button(238,y,120,54,"Clear",0,EDIT,0);
    button(368,y,116,54,"Done",1,EDIT,'I');
}
static int has_symbols(const char *s){
    while(*s){uint32_t code=next(&s);if(code>=0xe000&&code<0xe200)return 1;}return 0;
}
static void studio_view(void){
    header("nu_ Studio");
    int busy=job==RUN||job==CONVERT;
    int bottom=base_y();
    int output=busy||show_output;
    int y=129;
    text(32,y+21,MONO,20,ink,"Main.nu");
    right(477,y+21,REG,18,studio.locked?red:grey,studio.locked?"Read only":studio.touched?"Editing":"Saved on disk");
    int top=174;
    if(!focus){
        button(28,176,139,62,busy?"Stop":"Run",1,busy?STOP:SUBMIT,0);
        button(180,176,148,62,has_symbols(studio.data)?"Words":"Symbols",0,TOGGLE,0);
        button(341,176,143,62,"Programs",0,OPEN,PROGRAMS);
        top=262;
    }
    if(focus)bottom-=70;
    int edit_bottom=output?bottom-242:bottom;
    rounded(24,top,464,edit_bottom-top,21,paper);
    multiline(&studio,studio.data,top+6,edit_bottom-5,MONO,text_scale?23:20,ink,&studio.scroll,0);
    if(focus)tools_row(bottom+16,1);
    else if(output){
        int y2=edit_bottom+51;
        text(32,y2,SEMI,22,ui,busy?"Running in Linux":exit_code?"Check your code":"Output");
        if(busy){
            char tm[48];snprintf(tm,sizeof(tm),"%lld s",(now_ms()-started)/1000);
            right(477,y2,MONO,18,grey,tm);
            para(32,y2+52,420,4,REG,21,31,grey,job==CONVERT?"Converting your program between words and symbols.":"Compiling your program and starting the native nu_ runtime.");
        }else{
            button(339,y2-34,144,50,"Hide",0,SHOW,0);
            multiline(NULL,code_out,y2+18,bottom+7,MONO,text_scale?23:20,exit_code?red:ink,&output_scroll,0);
        }
    }
    if(!focus)navigation();
}
static void note_view(void){
    header("Notes");
    int bottom=base_y()-(focus?75:0);
    text(32,157,REG,19,grey,"Note.txt");
    right(477,157,SEMI,19,notes.locked?red:ui,notes.locked?"Read only":notes.touched?"Editing":"Saved on disk");
    multiline(&notes,notes.data,182,bottom,REG,text_scale?28:24,ink,&notes.scroll,0);
    if(focus)tools_row(bottom+18,1);else navigation();
}
static void term_view(void){
    header("Terminal");
    int y=base_y()-75;
    text(31,149,MONO,18,ui,"nu@nu-portal   ~");
    if(job==SHELL)right(478,149,REG,18,grey,"Running");
    else if(history_count)right(478,149,REG,18,grey,"One command at a time");
    if(!focus){
        button(28,y-77,137,57,"uname -a",0,QUICK,0);
        button(177,y-77,103,57,"ls -la",0,QUICK,1);
        button(292,y-77,100,57,"Last",0,HISTORY,0);
        button(404,y-77,80,57,"Clear",0,EDIT,0);
    }
    int bottom=y-(focus?18:99);
    rounded(23,174,466,bottom-174,20,paper);
    const char *intro="Linux shell\n\nEnter a command below. Each one starts in /home/nu.\n\nTry uname -a or id.";
    multiline(NULL,*term_out?term_out:intro,180,bottom-5,MONO,text_scale?22:19,ink,&term_scroll,1);
    single_entry(&term,y,"Enter a command",job==SHELL?STOP:SUBMIT);
    if(!focus)navigation();
}
static void command(const char *what){
    if(!*what){ime(1);return;}
    if(!strcmp(what,"clear")){term_out[0]=0;set_text(&term,"");ime(0);return;}
    const char *argv[]={"/bin/sh","-c",what,NULL};
    if(!run_job(SHELL,argv))return;
    if(strlen(term_out)+strlen(what)+16>sizeof(term_out))term_out[0]=0;
    int end=strlen(term_out);
    snprintf(term_out+end,sizeof(term_out)-end,"$ %s\n",what);
    for(int i=4;i>0;i--)memcpy(history[i],history[i-1],sizeof(history[i]));
    snprintf(history[0],sizeof(history[0]),"%.510s",what);
    if(history_count<5)history_count++;
    history_id=0;term_scroll=0;set_text(&term,"");
}
static void compile(int convert){
    if(studio.locked||!*studio.data){message("Open a nu_ program first");return;}
    const char *argv[]={"/bin/nu_","Main.nu",convert?(has_symbols(studio.data)?"--words":"--symbols"):"--native",NULL};
    if(run_job(convert?CONVERT:RUN,argv))show_output=0;
}
