// SPDX-License-Identifier: GPL-3.0-or-later
// nu_ Portal Linux PID 1. No Android paths, IPC endpoints or shared mountpoints.
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <net/if.h>
#include <net/route.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <termios.h>
#include <unistd.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/reboot.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/utsname.h>
#include <sys/wait.h>

static int mounted;
static void say(const char *text){
    ssize_t ignored=write(STDOUT_FILENO,text,strlen(text));(void)ignored;
}
static void shutdown_guest(int failed){
    signal(SIGCHLD,SIG_DFL);
    kill(-1,SIGTERM);
    usleep(65000);
    kill(-1,SIGKILL);
    for(int i=0;i<60;i++){
        int pid=waitpid(-1,NULL,WNOHANG);
        if(pid<0&&errno==ECHILD)break;
        if(!pid)usleep(15000);
    }
    sync();
    if(mounted){
        if(umount("/home")){failed=1;say("NU:DISK-BUSY\n");}
        else say("NU:DISK-CLOSED\n");
    }
    sync();
    say(failed?"NU:STOP-ERROR\n":"NU:SAFE-OFF\n");
    usleep(90000);
    reboot(RB_POWER_OFF);
    for(;;)pause();
}
static void fail(const char *message){
    say("NU:ERROR ");say(message);say("\n");
    sleep(2);
    shutdown_guest(1);
}
static void directory(const char *name){
    struct stat s;
    if(mkdir(name,0700)&&errno!=EEXIST)fail("Could not create a directory");
    if(lstat(name,&s)||!S_ISDIR(s.st_mode)||S_ISLNK(s.st_mode))fail("Invalid directory");
}
// The emulator has one fixed, private /24. No DHCP daemon, background
// connectivity probes, or root shell is required. DNS is on the virtual router.
static void address(struct sockaddr *out,const char *ip){
    struct sockaddr_in a={.sin_family=AF_INET};
    inet_pton(AF_INET,ip,&a.sin_addr);
    memcpy(out,&a,sizeof(a));
}
static int bring_up(int fd,const char *name,const char *ip,const char *mask){
    struct ifreq r={0};
    snprintf(r.ifr_name,sizeof(r.ifr_name),"%s",name);
    address(&r.ifr_addr,ip);
    if(ioctl(fd,SIOCSIFADDR,&r))return -1;
    address(&r.ifr_netmask,mask);
    if(ioctl(fd,SIOCSIFNETMASK,&r)||ioctl(fd,SIOCGIFFLAGS,&r))return -1;
    r.ifr_flags|=IFF_UP;
    return ioctl(fd,SIOCSIFFLAGS,&r);
}
static void network(void){
    int fd=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC,0);
    struct rtentry route={0};
    address(&route.rt_dst,"0.0.0.0");
    address(&route.rt_genmask,"0.0.0.0");
    address(&route.rt_gateway,"192.168.0.1");
    route.rt_flags=RTF_UP|RTF_GATEWAY;
    route.rt_dev="eth0";
    if(fd<0||bring_up(fd,"lo","127.0.0.1","255.0.0.0")||
       bring_up(fd,"eth0","192.168.0.100","255.255.255.0")||
       ioctl(fd,SIOCADDRT,&route)){
        // A missing virtual NIC must never block access to the user's files.
        dprintf(1,"NU:NET-OFFLINE %d\n",errno);
    }else say("NU:NET-CONFIGURED\n");
    if(fd>=0)close(fd);
}
int main(void){
    if(getpid()!=1)return 2;
    umask(0077);
    if(mount("devtmpfs","/dev","devtmpfs",MS_NOSUID|MS_NOEXEC,"mode=0755"))fail("Device filesystem");
    int port=open("/dev/ttyS0",O_RDWR|O_NOCTTY);
    if(port<0)fail("Virtual serial port");
    struct termios t;
    if(tcgetattr(port,&t))fail("Serial settings");
    cfmakeraw(&t);
    cfsetispeed(&t,B115200);cfsetospeed(&t,B115200);
    t.c_cflag|=CLOCAL|CREAD;
    t.c_cc[VMIN]=1;t.c_cc[VTIME]=0;
    if(tcsetattr(port,TCSANOW,&t))fail("Serial configuration");
    for(int fd=0;fd<3;fd++)if(dup2(port,fd)<0)fail("System console");
    if(port>2)close(port);
    say("NU:INIT\n");
    struct statvfs root;
    if(statvfs("/",&root)||!(root.f_flag&ST_RDONLY))fail("System must be read only");
    say("NU:READ-ONLY\n");
    unsigned long secure=MS_NOSUID|MS_NOEXEC|MS_NODEV;
    if(mount("proc","/proc","proc",secure,NULL))fail("Process list");
    if(mount("sysfs","/sys","sysfs",secure|MS_RDONLY,NULL))fail("Hardware status");
    if(mount("tmpfs","/tmp","tmpfs",secure,"size=24M,mode=1777"))fail("Temporary space");
    if(mount("tmpfs","/run","tmpfs",secure,"size=3M,mode=0755"))fail("Runtime");
    directory("/dev/pts");
    if(mount("devpts","/dev/pts","devpts",MS_NOSUID|MS_NOEXEC,"newinstance,mode=0620,ptmxmode=0666"))fail("Terminals");
    if(access("/dev/ptmx",F_OK)!=0 && symlink("pts/ptmx","/dev/ptmx"))fail("PTY device");
    if(chmod("/dev/null",0666)||chmod("/dev/zero",0666))fail("Standard devices");
    for(int i=0;i<300&&access("/dev/nvme1n1",F_OK);i++)usleep(20000);
    if(mount("/dev/nvme1n1","/home","ext4",secure|MS_NOATIME,"errors=remount-ro,commit=1"))fail("Home disk unavailable. Existing data kept.");
    mounted=1;
    say("NU:DISK-OPEN\n");
    directory("/home/nu");
    if(chown("/home/nu",1000,1000)||chmod("/home/nu",0700))fail("Private folder");
    if(sethostname("nu-portal",9))fail("Hostname");
    network();
    struct utsname kernel;
    if(!uname(&kernel))dprintf(1,"NU:KERNEL %s %s %s\n",kernel.sysname,kernel.release,kernel.machine);
    // Keep write access to the framebuffer in the UI process alone.
    int fb=open("/dev/fb0",O_RDWR);
    if(fb<0)fail("Guest display");
    if(fb!=3){if(dup2(fb,3)<0)fail("Display setup");close(fb);}
    if(chmod("/dev/fb0",0600)||chmod("/dev/ttyS0",0600))fail("Device ownership");
    if(clearenv()||setenv("HOME","/home/nu",1)||setenv("USER","nu",1)||setenv("LOGNAME","nu",1)
       ||setenv("SHELL","/bin/sh",1)||setenv("PATH","/usr/bin:/bin",1)||setenv("LANG","C.UTF-8",1)
       ||setenv("LC_ALL","C.UTF-8",1)||setenv("PYTHONDONTWRITEBYTECODE","1",1)||setenv("TERM","dumb",1))fail("Environment");
    for(int attempt=0;attempt<2;attempt++){
        pid_t ui=fork();
        if(ui<0)fail("Starting Home");
        if(ui==0){
            struct rlimit zero={0,0};
            if(setrlimit(RLIMIT_CORE,&zero)||setgroups(0,NULL)||setresgid(1000,1000,1000)||
               setresuid(1000,1000,1000)||prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)||chdir("/home/nu"))_exit(127);
            execl("/sbin/nu-home","nu-home",(char *)NULL);
            _exit(127);
        }
        int status=0;
        for(;;){
            pid_t ended=waitpid(-1,&status,0);
            if(ended==ui)break;
            if(ended<0&&errno!=EINTR)fail("Session state");
        }
        if(WIFEXITED(status)&&WEXITSTATUS(status)==42)shutdown_guest(0);
        say("NU:HOME-RESTART\n");
        usleep(250000);
    }
    fail("Linux desktop stopped");
    return 1;
}
