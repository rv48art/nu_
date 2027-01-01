// SPDX-License-Identifier: GPL-3.0-or-later
#include "editor.h"
#include "online.h"
static char reply[580],question[520];
static int next_app;
static const char *quick_questions[]={"What OS is this?","Teach me nu_","News","Phone apps"};
static void answer(const char *original){
    if(!*original){ime(1);return;}
    char query[540]="s",out[512];int n=1;
    for(const unsigned char *p=(const unsigned char *)original;*p&&n<535;p++){
        if(*p=='?'||*p=='!'||*p=='.'||*p==',')continue;
        if(isspace(*p)){if(n>1&&query[n-1]!=' ')query[n++]=' ';}
        else query[n++]=(char)tolower(*p);
    }
    while(n>1&&query[n-1]==' ')n--;
    query[n]=0;
    const char *verbs[]={"please ","open ","launch ","start ","show me ","show "};
    for(size_t i=0;i<sizeof(verbs)/sizeof(*verbs);i++){
        size_t k=strlen(verbs[i]);
        if(!strncmp(query+1,verbs[i],k))memmove(query+1,query+1+k,strlen(query+1+k)+1);
    }
    snprintf(question,sizeof(question),"%.510s",original);
    next_app=0;
    if(!event(LIB "Ask.nub",query,NULL,NULL,out,sizeof(out)))strcpy(reply,"I couldn't load my skills. Please try again.");
    else{
        char *description=out,*act=strsep(&description,"\n");
        const char *map[]={"","term","studio","files","notes","calc","system","theme","ask","portal","apps","","","web","guard","oidar","phone","games","mobile","news"};
        for(int i=1;i<=HEADLINES;i++)if(!strcmp(act,map[i]))next_app=i;
        if(!strcmp(act,"example"))next_app=STUDIO;
        if(!strcmp(act,"time")){
            update_clock();
            snprintf(reply,sizeof(reply),"%s  ·  %s%s",clock_text,date_text,have_zone?"":" UTC");
        }else if(!strcmp(act,"system")){
            snprintf(reply,sizeof(reply),"This is nu_ OS running Linux %s on a %s virtual CPU. Your Android system is still running.",kernel.release,kernel.machine);
        }else snprintf(reply,sizeof(reply),"%s",description?description:"Try asking about Linux.");
    }
    set_text(&ask,"");ime(0);
    printf("NU:ANSWER %d\n",next_app);dirty=1;
}
static void assistant_view(void){
    header("Ask auku_");
    int y=base_y()-75;
    if(focus){
        text(32,165,SEMI,23,ui,"Linux skills");
        para(32,214,439,(y-223)/32,REG,21,32,grey,"Try news, web, games, Guard or Oidar.");
    }else{
        text(33,167,SEMI,19,ui,"LINUX");
        if(*question){
            rounded(28,199,456,100,21,paper);
            para(48,241,408,2,REG,21,29,ink,question);
            int next_y=para(33,364,442,6,REG,23,32,ink,reply);
            if(next_app){
                char label[80];
                snprintf(label,sizeof(label),"Open %s",next_app==APPS?"Apps":next_app==HEADLINES?"world news":next_app==PHONE?"phone apps":next_app==GAMES?"games":next_app==MOBILE?"phone assistant":titles[next_app]);
                button(28,smaller(567,next_y+7),317,65,label,1,ASK_LINK,next_app);
            }
        }else{
            text(31,261,SEMI,38,ink,"What would you");
            text(31,307,SEMI,38,ink,"like to do?");
            para(33,373,438,5,REG,23,33,grey,
                "I can open your apps and games, fetch headlines or help you write nu_ code.");
        }
        button(249,125,236,63,"Phone assistant",0,OPEN,MOBILE);
        for(int i=0;i<4;i++)button(28+(i%2)*236,y-161+(i/2)*74,220,60,quick_questions[i],0,CHOOSE,i);
    }
    single_entry(&ask,y,"Ask about this session",SUBMIT);
    if(!focus)navigation();
}
typedef struct {char name[256];long size;int directory;} Entry;
static Entry entries[160];
static int files_count,file_top,file_over;
static char selected[256];
#include "programs.h"
static int sort_entries(const void *a,const void *b){
    return strcasecmp(((const Entry *)a)->name,((const Entry *)b)->name);
}
static void list_files(void){
    DIR *d=opendir(".");
    files_count=0;file_over=0;
    if(!d)return;
    struct dirent *entry;
    while((entry=readdir(d))){
        if(entry->d_name[0]=='.'||strpbrk(entry->d_name,"\r\n\t"))continue;
        struct stat st;
        if(fstatat(dirfd(d),entry->d_name,&st,AT_SYMLINK_NOFOLLOW))continue;
        if(files_count>=160){file_over=1;break;}
        Entry *e=&entries[files_count++];
        snprintf(e->name,sizeof(e->name),"%s",entry->d_name);
        e->size=st.st_size;e->directory=!S_ISREG(st.st_mode);
    }
    closedir(d);qsort(entries,files_count,sizeof(Entry),sort_entries);
    file_top=clamp(file_top,0,bigger(files_count-6,0));
}
static void files_view(void){
    header("Files");
    text(32,169,MONO,23,ink,"/home/nu");
    char count[72];snprintf(count,sizeof(count),"%d%s visible",files_count,file_over?"+":"");
    right(477,168,REG,20,grey,count);
    for(int i=0;i<6&&file_top+i<files_count;i++){
        Entry *e=&entries[file_top+i];
        int y=206+i*94;
        row(32,y,448,edge);
        rounded(38,y+24,36,47,7,raised);
        for(int j=0;j<3;j++)pill(46,y+36+9*j,20-5*(j==2),3,ui);
        label(95,y+42,SEMI,21,ink,e->name,331);
        char info[64];
        if(e->directory)strcpy(info,"Open in Terminal");
        else if(e->size>MAXTEXT)snprintf(info,sizeof(info),"%ld KiB   ·   Open in Terminal",e->size>>10);
        else snprintf(info,sizeof(info),"%ld bytes",e->size);
        text(96,y+72,REG,17,grey,info);
        if(!e->directory&&e->size<=MAXTEXT)arrow(454,y+47,1,ui);
        hit(23,y,464,94,READ,file_top+i);
    }
    if(!files_count)text(32,323,REG,22,grey,"This folder is empty.");
    if(files_count>6){
        button(28,806,215,68,"Previous",0,PREV,0);
        button(267,806,216,68,"Next",0,NEXT,0);
    }else{
        para(33,816,446,3,REG,19,27,grey,"Tap a text file to read it. Use Terminal to manage folders and other files.");
    }
    navigation();
}
static void view_file(int i){
    if(i<0||i>=files_count)return;
    Entry *e=&entries[i];
    if(e->directory||e->size>MAXTEXT){message("Use Terminal to open this item");return;}
    if(!strcmp(e->name,notes.name)){open_app(NOTES);return;}
    if(!strcmp(e->name,studio.name)){open_app(STUDIO);return;}
    int n=read_file(e->name,reader.data,sizeof(reader.data));
    if(n<0){message("Choose a small text file");return;}
    reader_from=FILES;reader.scroll=0;
    snprintf(selected,sizeof(selected),"%s",e->name);open_app(VIEW);
}
static void reader_view(void){
    header("Preview");label(32,166,SEMI,24,ink,selected,442);
    if(reader_from==PROGRAMS||is_program(selected)){preview_program();return;}
    multiline(NULL,*reader.data?reader.data:"Empty file",202,vh-111,REG,text_scale?26:22,ink,&reader.scroll,0);
    navigation();
}
static char num[48]="0",saved_num[48],operation[96];
static int op=-1,replace_number;
static const char *keys[]={"C","±","Del","÷","7","8","9","×","4","5","6","−","1","2","3","+","0","00","="};
static const char *operators[]={"+","−","×","÷"};
static void calculate(int id){
    if(id==0){op=-1;replace_number=0;strcpy(num,"0");operation[0]=0;return;}
    if(id==1){
        if(!strcmp(num,"0")||!isdigit((unsigned char)num[strlen(num)-1]))return;
        if(num[0]=='-')memmove(num,num+1,strlen(num));
        else if(strlen(num)<20){memmove(num+1,num,strlen(num)+1);num[0]='-';}
        return;
    }
    if(id==2){
        if(replace_number||strlen(num)<2||(num[0]=='-'&&strlen(num)==2))strcpy(num,"0");
        else num[strlen(num)-1]=0;
        replace_number=0;return;
    }
    if((id<16&&id%4==3)||id==18){
        if(!*num||strpbrk(num,".eE")||!isdigit((unsigned char)num[strlen(num)-1])){message("Use whole numbers as inputs");return;}
        if(id==18){
            if(op<0||replace_number)return;
            char a[64],b[64],c[16],out[48];
            snprintf(a,sizeof(a),"i%s",saved_num);snprintf(b,sizeof(b),"i%s",num);snprintf(c,sizeof(c),"i%d",op);
            snprintf(operation,sizeof(operation),"%.32s %s %.32s =",saved_num,operators[op],num);
            if(op==3&&!strcmp(num,"0"))strcpy(num,"Undefined");
            else if(!event(LIB "Calculate.nub",a,b,c,out,sizeof(out)))strcpy(num,"Out of range");
            else{snprintf(num,sizeof(num),"%s",out);puts("NU:CALCULATED");}
            op=-1;replace_number=1;return;
        }
        op=3-(id/4);strcpy(saved_num,num);
        snprintf(operation,sizeof(operation),"%s %s",num,operators[op]);replace_number=1;
    }else{
        if(replace_number||!strcmp(num,"0"))num[0]=0;
        if(replace_number&&op<0)operation[0]=0;
        replace_number=0;
        if(!*num&&id==17)strcpy(num,"0");
        else if(strlen(num)+strlen(keys[id])<=15)strcat(num,keys[id]);
    }
}
static void calculator_view(void){
    header("Calculator");
    int y=394;
    label(32,179,REG,19,grey,"Whole number inputs",428);
    int size=24;
    while(size>14&&measure(REG,size,operation)>444)size--;
    right(476,258,REG,size,grey,operation);
    size=66;
    while(size>17&&measure(SEMI,size,num)>444)size--;
    right(476,348,SEMI,size,ink,num);
    for(int i=0;i<19;i++){
        int x=28+(i%4)*117,top=y+(i/4)*101;
        Ink bg=i==18?ui:i<3?raised:paper;
        int w=i==18?222:105;
        rounded(x,top,w,89,29,bg);
        center(x+w/2,top+55,SEMI,i==2?23:32,i==18?black:i%4==3?ui:ink,keys[i]);
        hit(x,top,w,89,KEYPAD,i);
    }
    navigation();
}
static void app_opened(int id){
    if(id==FILES)list_files();
    if(id==NOTES)reload(&notes,"");
    if(id==STUDIO){reload(&studio,"");if(job==IDLE&&!show_output)studio.scroll=0;}
}
static void app_draw(void){
    draw_lines=0;
    switch(app){
        case FILES:files_view();break;
        case VIEW:reader_view();break;
        case PROGRAMS:programs_view();break;
        case TERM:term_view();break;
        case STUDIO:studio_view();break;
        case NOTES:note_view();break;
        case CALC:calculator_view();break;
        case ASK:assistant_view();break;
        case WEB:web_view();break;
        case GUARD:guard_view();break;
    }
}
static void submit(void){
    if(app==TERM)command(term.data);
    else if(app==ASK)answer(ask.data);
    else if(app==WEB)fetch(0);
    else if(app==STUDIO)compile(0);
}
static void app_key(int key,const char *s){
    if(!focus)return;
    if(key=='E'&&(app==TERM||app==ASK||app==WEB)){submit();return;}
    Editor *e=active();
    if(edit(e,key,s))e->scroll=-1;
}
static void app_action(Hit h,int x,int y,int hold){
    (void)hold;
    switch(h.act){
        case INPUT:ime(1);break;
        case CURSOR:cursor_at(x,y);break;
        case KEYPAD:calculate(h.id);break;
        case READ:view_file(h.id);break;
        case STOP:check_job(1);break;
        case FETCH:fetch(h.id);break;
        case AUDIT:{
            const char *argv[]={"/bin/guard",NULL};
            run_job(VERIFY,argv);break;
        }
        case QUICK:command(h.id?"ls -la":"uname -a");break;
        case SUBMIT:submit();break;
        case CHOOSE:answer(quick_questions[h.id]);break;
        case ASK_LINK:open_app(h.id);break;
        case NEXT:file_top=smaller(files_count-6,file_top+6);break;
        case PREV:file_top=bigger(0,file_top-6);break;
        case EDIT:
            if(!h.id){term_out[0]=0;set_text(&term,"");}
            else if(h.id=='I'){ime(0);if(!save_all())message("Could not save your file");}
            else app_key(h.id,NULL);
            break;
        case HISTORY:
            if(history_count&&!job){set_text(&term,history[history_id++%history_count]);ime(1);}
            else message("No commands available");
            break;
        case SHOW:show_output=0;break;
        case SAMPLE:choose_program(h.id);break;
        case COPY_PROGRAM:copy_program();break;
        case TOGGLE:if(!job)compile(1);break;
    }
}
static void app_scroll(int distance,int y){
    if(app==STUDIO&&show_output&&y>=vh-333){output_scroll=clamp(output_scroll+distance,0,MAXRESULT);dirty=1;return;}
    int *s=app==WEB?&web_scroll:app==FILES?&file_top:app==VIEW?&reader.scroll:app==NOTES?&notes.scroll:app==STUDIO?&studio.scroll:app==TERM?&term_scroll:NULL;
    if(s){
        if(app==FILES)*s=clamp(*s+distance,0,bigger(0,files_count-6));
        else if(app==TERM)*s=clamp(*s-distance,0,MAXRESULT);
        else *s=clamp(*s+distance,0,MAXRESULT);
        dirty=1;
    }
}
