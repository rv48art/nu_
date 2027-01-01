// SPDX-License-Identifier: GPL-3.0-or-later
// Private Linux session and process runner. Host app selection stays in Android.
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/sysinfo.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <dirent.h>
#include <signal.h>
#include <time.h>
#include <fcntl.h>
#include <poll.h>
#include <ctype.h>
#include <stdarg.h>
#include <limits.h>
#define LIB "/usr/share/nu/programs/"
enum { HOME, TERM, STUDIO, FILES, NOTES, CALC, SYSTEM, STYLE, ASK, PORTAL, APPS, VIEW, PROGRAMS, WEB, GUARD, OIDAR, PHONE, GAMES, MOBILE, HEADLINES, GUARD_PHONE, NAPP };
enum { IDLE, SHELL, RUN, CONVERT, BROWSE, VERIFY };
enum { MAXTEXT=8192, MAXRESULT=12288 };
static int app=HOME,prev=HOME,focus,dirty=1,running=1,back_to=HOME;
static int reader_from=FILES;
static int boot_count,theme_text,theme_ui,pinned[3],text_scale,offset_mins,have_zone;
static char titles[NAPP][32],clock_text[32],date_text[72],banner[112];
static const char *tag[]={"HOME","TERMINAL","STUDIO","FILES","NOTES","CALCULATOR","SYSTEM","APPEARANCE","ASK","PORTAL","APPS","READER","PROGRAMS","WEB","GUARD","OIDAR","PHONE","GAMES","MOBILE","HEADLINES","GUARDPHONE"};
static long long banner_until,last_input,refresh;
static struct utsname kernel;
static long long now_ms(void){
    struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);
    return 1000LL*t.tv_sec+t.tv_nsec/1000000;
}
static void message(const char *s){
    snprintf(banner,sizeof(banner),"%s",s);banner_until=now_ms()+2400;dirty=1;
}
static void ime(int value){
    if(focus!=value){focus=value;printf("NU:IME %d\n",focus);dirty=1;}
}
static void update_clock(void){
    time_t t=time(NULL)+(offset_mins*60);
    struct tm tm;
    if(gmtime_r(&t,&tm)){
        strftime(clock_text,sizeof(clock_text),"%H:%M",&tm);
        strftime(date_text,sizeof(date_text),"%A, %d %B",&tm);
    }
}
static int read_file(const char *path,char *buf,int max){
    int fd=open(path,O_NOFOLLOW|O_RDONLY|O_CLOEXEC|O_NONBLOCK);
    if(fd<0)return errno==ENOENT?-1:-2;
    struct stat s;
    if(fstat(fd,&s)||!S_ISREG(s.st_mode)||s.st_size<0||s.st_size>=max){close(fd);return -2;}
    int len=0;
    while(len<max){
        ssize_t n=read(fd,buf+len,(size_t)(max-len));
        if(n<0&&errno==EINTR)continue;
        if(!n)break;
        if(n<0){close(fd);return -2;}len+=n;
    }
    close(fd);
    if(len>=max||memchr(buf,0,len))return -2;
    buf[len]=0;
    const char *p=buf;
    while(*p){
        uint32_t cp=next(&p);
        if(cp==0xfffd||(cp<32&&cp!=10&&cp!=13&&cp!=9))return -2;
    }
    return len;
}
static int write_file(const char *name,const char *s){
    int dir=open(".",O_RDONLY|O_DIRECTORY|O_CLOEXEC);
    if(dir<0)return 0;
    char tmp[]=".nu-write-XXXXXX";
    int fd=mkostemp(tmp,O_CLOEXEC);
    if(fd<0){close(dir);return 0;}
    size_t left=strlen(s);
    while(left){
        ssize_t n=write(fd,s,left);
        if(n<0&&errno==EINTR)continue;
        if(n<=0)break;
        left-=(size_t)n;s+=n;
    }
    int ok=!left&&fsync(fd)==0;
    if(close(fd))ok=0;
    if(ok&&!rename(tmp,name))ok=fsync(dir)==0;
    else{unlink(tmp);ok=0;}
    close(dir);
    return ok;
}
typedef struct {char data[MAXTEXT+1];int pos,scroll,touched,locked;const char *name;} Editor;
static Editor notes={.name="Note.txt"},studio={.name="Main.nu"},term,ask,reader,web;
static Editor *active(void){
    return app==NOTES?&notes:app==STUDIO?&studio:app==TERM?&term:app==ASK?&ask:app==WEB?&web:NULL;
}
static int at_boundary(const char *s,int p){return (s[p]&0xc0)!=0x80;}
static void set_text(Editor *e,const char *s){
    snprintf(e->data,sizeof(e->data),"%s",s);
    e->pos=strlen(e->data);e->scroll=0;
}
static void reload(Editor *e,const char *fallback){
    if(e->touched)return;
    int n=read_file(e->name,e->data,sizeof(e->data));e->locked=n< -1;
    if(e->locked)set_text(e,"Cannot edit this file. Keep plain UTF-8 text up to 8 KiB here.");
    else if(n<0)set_text(e,fallback);
    else e->pos=n;
    e->scroll=0;
}
static int save(Editor *e){
    if(!e->touched)return 1;
    if(e->locked||!write_file(e->name,e->data))return 0;
    e->touched=0;return 1;
}
static int save_all(void){
    int note_ok=save(&notes),studio_ok=save(&studio);
    return note_ok&&studio_ok;
}
static int settings(void){
    char buf[192];
    snprintf(buf,sizeof(buf),"nu1 %d %d %d %d %d %d %d %d\n",boot_count,theme_text,theme_ui,pinned[0],pinned[1],pinned[2],text_scale,round_ui);
    ink=colours[theme_text];ui=colours[theme_ui];
    return write_file(".desktop",buf);
}
static int is_pin(int id){
    for(int i=0;i<3;i++)if(pinned[i]==id)return i;
    return -1;
}
static int pinnable(int id){return (id>HOME&&id<APPS)||(id>=WEB&&id<=OIDAR);}
static void toggle_pin(int id){
    if(!pinnable(id))return;
    int index=is_pin(id);
    if(index>=0){
        for(int i=index;i<2;i++)pinned[i]=pinned[i+1];
        pinned[2]=0;message("Removed from Home");
    }else{
        index=is_pin(0);
        if(index<0){message("Hold a shortcut to make room");return;}
        pinned[index]=id;message("Added to Home");
    }
    if(!settings())message("Could not save your shortcuts");
}
static pid_t spawn(const char *const *argv,int *fd,int restricted){
    int f[2];
    if(pipe2(f,O_CLOEXEC))return -1;
    pid_t pid=fork();
    if(!pid){
        signal(SIGPIPE,SIG_DFL);
        int null=open("/dev/null",O_RDONLY|O_CLOEXEC);
        if(null<0||setsid()<0||dup2(null,0)<0||dup2(f[1],1)<0||dup2(f[1],2)<0)_exit(126);
        close(f[0]);close(f[1]);close(null);
        struct rlimit cpu={restricted?60:8,restricted?62:9},fds={64,64},procs={40,40},space={96U<<20,96U<<20},bytes={16U<<20,16U<<20};
        if(setrlimit(RLIMIT_CPU,&cpu)||setrlimit(RLIMIT_NOFILE,&fds)||setrlimit(RLIMIT_NPROC,&procs)||
           setrlimit(RLIMIT_AS,&space)||setrlimit(RLIMIT_FSIZE,&bytes)||prctl(PR_SET_PDEATHSIG,SIGKILL))_exit(126);
        execv(argv[0],(char *const *)argv);_exit(127);
    }
    close(f[1]);
    if(pid<0){close(f[0]);return -1;}
    *fd=f[0];return pid;
}
static int event(const char *path,const char *a,const char *b,const char *c,char *out,int size){
    const char *argv[]={"/bin/nu-native","--event",path,a,b,c,NULL};
    int fd=0,status=0,n=0;
    pid_t pid=spawn(argv,&fd,0);
    if(pid<0)return 0;
    while(n<size-1){
        ssize_t got=read(fd,out+n,size-1-n);
        if(got<0&&errno==EINTR)continue;
        if(got<=0)break;
        n+=got;
    }
    close(fd);
    if(waitpid(pid,&status,0)!=pid||!WIFEXITED(status)||WEXITSTATUS(status))return 0;
    while(n&&(out[n-1]=='\r'||out[n-1]=='\n'))--n;
    out[n]=0;
    return n>0;
}
static int session(void){
    signal(SIGPIPE,SIG_IGN);
    if(getuid()!=1000||geteuid()!=1000||prctl(PR_SET_DUMPABLE,0)||uname(&kernel))return 0;
    char buf[400];
    if(!event(LIB "Home.nub",NULL,NULL,NULL,buf,sizeof(buf)))return 0;
    char *rest=buf;
    for(int i=1;i<=OIDAR;i++){
        if(!pinnable(i))continue;
        char *s=strsep(&rest,"\n");if(!s||!*s||strlen(s)>=sizeof(titles[i]))return 0;
        strcpy(titles[i],s);
    }
    if(read_file(".desktop",buf,sizeof(buf))>=0){
        int n[8]={0};
        if(sscanf(buf,"nu1 %8d %2d %2d %2d %2d %2d %2d %1d",&n[0],&n[1],&n[2],&n[3],&n[4],&n[5],&n[6],&n[7])>=7){
            boot_count=clamp(n[0],0,9999999);theme_text=clamp(n[1],0,6);theme_ui=clamp(n[2],0,6);
            for(int i=0;i<3;i++)pinned[i]=pinnable(n[3+i])?n[3+i]:0;
            text_scale=clamp(n[6],0,1);round_ui=n[7]==1;
        }
    }
    boot_count++;
    if(!settings())message("Storage needs attention");
    reload(&notes,"");
    if(read_file(LIB "hello.nu",buf,sizeof(buf))<=0)return 0;
    reload(&studio,buf);
    if(access("Main.nu",F_OK)&&errno==ENOENT){studio.touched=1;if(!save(&studio))message("Check available disk space");}
    if(access("Readme.txt",F_OK)&&errno==ENOENT){
        int written=write_file("Readme.txt",
            "Welcome to nu_ OS\n\nThis Linux system has a private disk. Keep your work in /home/nu. Removing Portal or clearing its app data removes this disk.\n\n"
            "Hold an icon in Apps to add it to Home. Use nu_ Portal to save and shut down.\n\n"
            "Open Studio to run Main.nu. Choose Programs to start a new file, run a sample or inspect the Linux app sources. Existing code stays in Files.\n\nIn Terminal, try:\n\nuname -a\nid\nls -la\ncat /etc/os-release\nnu_ Main.nu --native\nnu_ Main.nu --symbols\nnu_ Main.nu --build Demo.nub\nnu-native Demo.nub\n\n"
            "Terminal runs one command at a time. Use cd folder && command for other folders. Try web check, web news or web example.com. Apps opens your Android library under Phone apps.\n");
        if(!written)message("Could not save the guide");
    }
    update_clock();return 1;
}
static int job,jobfd=-1,result_size,jobpid,output_scroll,term_scroll,show_output,exit_code;
static long long started;
static char result[MAXRESULT+1],term_out[MAXRESULT+1],code_out[MAXRESULT+1],history[5][512];
static int history_count,history_id;
static char web_out[MAXRESULT+1],guard_out[MAXRESULT+1];
static int web_scroll,guard_status;
static void finish_job(int status,int timeout){
    int was=job;
    kill(-jobpid,SIGKILL);
    close(jobfd);jobfd=-1;jobpid=0;job=IDLE;
    exit_code=timeout?124:WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
    result[result_size]=0;
    for(int i=0;i<result_size;i++){
        if((unsigned char)result[i]<32&&result[i]!='\n')result[i]=' ';
    }
    if(timeout)snprintf(result,sizeof(result),"%s",timeout==2?"Stopped.":"Time limit reached. Try a shorter command.");
    else if(result_size==MAXRESULT)snprintf(result+MAXRESULT-40,41,"\n[Output limited to 12 KiB]\n");
    if(was==SHELL){
        int n=strlen(term_out);
        if(n+strlen(result)+32>=sizeof(term_out))n=0;
        snprintf(term_out+n,sizeof(term_out)-n,"%.*s%s%s",MAXRESULT-48,result,*result&&result[strlen(result)-1]!='\n'?"\n":"",exit_code&&!timeout?"[Command failed]\n":"");
        if(n==0&&!*result)strcpy(term_out,"Done.\n");
        term_scroll=0;
        reload(&notes,"");reload(&studio,"");
    }else if(was==BROWSE||was==VERIFY){
        char *to=was==BROWSE?web_out:guard_out;
        snprintf(to,MAXRESULT+1,"%s",*result?result:"No output. Try again.");
        if(was==BROWSE)web_scroll=0;
        else guard_status=exit_code?-1:1;
    }else if(was==CONVERT&&!exit_code&&*result&&strlen(result)<=MAXTEXT){
        set_text(&studio,result);studio.touched=1;show_output=0;
        message(save(&studio)?"Converted and saved":"Converted · disk full");
    }else{
        snprintf(code_out,sizeof(code_out),"%s",*result?result:exit_code?"The program stopped.":"Finished with no printed values.");
        show_output=1;output_scroll=0;
    }
    printf("NU:JOB-DONE %d %d\n",was,exit_code);dirty=1;
}
static void check_job(int cancel){
    if(!job)return;
    char buf[1024];
    for(int i=0;i<64;i++){
        ssize_t got=read(jobfd,buf,sizeof(buf));
        if(got<=0)break;
        int n=smaller((int)got,MAXRESULT-result_size);
        memcpy(result+result_size,buf,(size_t)n);result_size+=n;
    }
    int status=0;
    pid_t pid=waitpid(jobpid,&status,WNOHANG);
    if(pid==jobpid){
        while(result_size<MAXRESULT){
            ssize_t n=read(jobfd,result+result_size,MAXRESULT-result_size);
            if(n<=0)break;
            result_size+=n;
        }
        finish_job(status,0);return;
    }
    if(cancel||now_ms()-started>90000||pid<0){
        kill(-jobpid,SIGKILL);kill(jobpid,SIGKILL);
        while(waitpid(jobpid,&status,0)<0&&errno==EINTR){}
        finish_job(status,cancel?2:1);
    }
}
static int run_job(int which,const char *const *argv){
    if(job){message("Finish the running command first");return 0;}
    if(!save_all()){message("Free disk space and save first");return 0;}
    int fd;
    pid_t pid=spawn(argv,&fd,1);
    if(pid<0){message("Linux could not start the process");return 0;}
    job=which;started=now_ms();jobpid=pid;jobfd=fd;result[0]=0;result_size=0;
    if(fcntl(fd,F_SETFL,O_NONBLOCK)<0){kill(pid,SIGKILL);check_job(1);return 0;}
    printf("NU:JOB %d\n",job);ime(0);dirty=1;return 1;
}
