/* SPDX-License-Identifier: Apache-2.0
 * Offline ARM64 VM. Start the supplier's unmodified secure_env executable
 * with the same virtual console channels as Cuttlefish. No Android protocol
 * is implemented here. No keys, credentials or message contents are handled.
 * The support process runs as an unprivileged user on a disposable RAM disk.
 */
#include <unistd.h>
#include <fcntl.h>
#include <grp.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <errno.h>
#include <pthread.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static void require_ok(int condition, const char* message) {
    if (!condition) {
        fprintf(stderr, "Host setup failed at %s (%d)\n", message, errno);
        _exit(70);
    }
}
static int extra[16], used;
static int reserved_channel(void) {
    int fd[2];
    require_ok(used<16 && socketpair(AF_UNIX, SOCK_STREAM, 0, fd)==0, "private control socket");
    extra[used++]=fd[1];
    return fd[0];
}
/* The stock Cuttlefish service expects separate pipe descriptors in each
 * direction, including ordinary FIFO semantics for poll and read. Bridge
 * them to the Linux virtio ports without interpreting any bytes. */
struct bridge {int from,to;};
static void erase(volatile unsigned char* p,size_t n) {
    while(n--)*p++=0;
}
static void *forward(void *arg) {
    const struct bridge *b=arg;
    unsigned char buffer[4096];
    for (;;) {
        struct pollfd fd={.fd=b->from,.events=POLLIN};
        int ready=poll(&fd,1,-1);
        if(ready<0 && errno==EINTR)continue;
        if(ready<=0 || !(fd.revents & POLLIN))break;
        ssize_t got=read(b->from,buffer,sizeof(buffer));
        if(got<0 && (errno==EAGAIN || errno==EINTR))continue;
        if(got<=0)break;
        for(ssize_t p=0;p<got;) {
            ssize_t n=write(b->to,buffer+p,(size_t)(got-p));
            if(n<0 && errno==EINTR)continue;
            if(n<=0)goto finished;
            p+=n;
        }
        erase(buffer,sizeof(buffer));
    }
finished:
    erase(buffer,sizeof(buffer));
    fputs("NU-HOST-CHANNEL-CLOSED\n",stderr);
    close(b->from);
    close(b->to);
    return NULL;
}
static void pump(struct bridge *b){
    pthread_t pid;
    require_ok(pthread_create(&pid,NULL,forward,b)==0 && pthread_detach(pid)==0,"FIFO thread");
}
int main(int argc, char **argv) {
    int standalone=argc==2 && !strcmp(argv[1],"check");
    require_ok(standalone || (argc==2 && !strcmp(argv[1],"pair")), "profile");
    require_ok(getuid()==0 && chdir("/work")==0, "temporary mount");
    umask(0077);
    int input[5],output[5];
    struct bridge channels[10]={0};
    const char* id[]={"keymaster","gatekeeper","oemlock","keymint","weaver"};
    for (int i=0;i<5;i++){
        if (standalone) {
            input[i]=reserved_channel();
            output[i]=dup(input[i]);
            require_ok(output[i]>=0,"isolated check");
        }
        else {
            char device[56];
            snprintf(device,sizeof(device),"/run/org.nu.virtual.%d",i+1);
            int serial=open(device,O_RDWR|O_NOCTTY|O_CLOEXEC);
            struct stat st;
            require_ok(serial>=0 && fstat(serial,&st)==0 && S_ISCHR(st.st_mode), "dedicated virtual serial port");
            int in[2],out[2],other=fcntl(serial,F_DUPFD_CLOEXEC,3);
            require_ok(other>=0 && pipe(in)==0 && pipe(out)==0,"serial FIFOs");
            input[i]=in[0];output[i]=out[1];
            channels[2*i]=(struct bridge){serial,in[1]};
            channels[2*i+1]=(struct bridge){out[0],other};
        }
    }
    int events=reserved_channel(), control=reserved_channel(), ui=reserved_channel();
    require_ok(setgroups(0,NULL)==0 && setgid(12345)==0 && setuid(12345)==0, "support UID");
    require_ok(getuid()==12345 && geteuid()==12345 && getgid()==12345 && prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)==0, "drop permissions");
    char values[13][80];
    int n=0;
    for (int i=0;i<5;i++){
        snprintf(values[n++],80,"-%s_fd_in=%d",id[i],input[i]);
        snprintf(values[n++],80,"-%s_fd_out=%d",id[i],output[i]);
    }
    snprintf(values[n++],80,"-kernel_events_fd=%d",events);
    snprintf(values[n++],80,"-snapshot_control_fd=%d",control);
    snprintf(values[n++],80,"-confui_server_fd=%d",ui);
    char *args[22]={"/bin/secure_env","-tpm_impl=in_memory","-keymint_impl=tpm",
        "-gatekeeper_impl=tpm","-oemlock_impl=tpm","-weaver_storage_path=/work/weaver.json",NULL};
    for(int k=0;k<n;k++)args[6+k]=values[k];
    args[6+n]=NULL;
    pid_t pid=fork();
    require_ok(pid>=0, "start");
    if (pid==0) {
        for(int k=0;k<used;k++)close(extra[k]);
        if (!standalone) for(int k=0;k<5;k++){
            close(channels[2*k].to);
            close(channels[2*k+1].from);
        }
        int logs=open("/work/host.log",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
        require_ok(logs>=0 && dup2(logs,1)>=0 && dup2(logs,2)>=0, "private output");
        close(logs);
        execv(args[0],args);
        _exit(71);
    }
    for(int k=0;k<5;k++) {close(input[k]);close(output[k]);}
    close(events); close(control); close(ui);
    if (!standalone) for(int k=0;k<10;k++)pump(&channels[k]);
    int status=0;
    for (int step=0;step<7200;step++){
        sleep(1);
        pid_t polled=waitpid(pid,&status,WNOHANG);
        if(polled<0 && errno==EINTR)continue;
        if(polled!=0){
            fprintf(stderr,"NU-SERVICE-STOP %d\n",status);
            return 1;
        }
        if(step==19) {
            puts("NU-OFFICIAL-PROVIDER-ALIVE");
            fflush(stdout);
        }
        if (standalone && step>=29) {
            puts("NU-ISOLATED-PROCESS-TEST");
            return 0;
        }
    }
    return 2;
}
