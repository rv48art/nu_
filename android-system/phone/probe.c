/* Android NDK diagnostic for the private kernel VM.
 * The only nu_ program is compiled in. No executable files are accepted.
 * No accounts, radios, Android services or Binder clients are attached.
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/android/binder.h>
#include <linux/android/binderfs.h>
#include <sys/ioctl.h>
#include <sys/utsname.h>
#include <unistd.h>
#define NU_APP_HOST
#include "native.c"
#include "Sample.inc"
_Noreturn static void fail(void) {
    fputs("NU-NATIVE-ERROR\n",stderr);
    exit(4);
}
static void app_write(const void *src, size_t length) {
    if (fwrite(src,1,length,stdout)!=length) fail();
}
static int driver(void) {
    int ctl=open("/dev/binderfs/binder-control",O_RDWR|O_CLOEXEC);
    if(ctl<0){perror("binder-control");return 2;}
    struct binderfs_device node={.name="nu-test"};
    if(ioctl(ctl,BINDER_CTL_ADD,&node)<0){perror("binderfs test node");close(ctl);return 2;}
    close(ctl);
    int fd=open("/dev/binderfs/nu-test",O_RDWR|O_CLOEXEC);
    if(fd<0){perror("binder test node");return 2;}
    struct binder_version v={0};
    if(ioctl(fd,BINDER_VERSION,&v)<0){perror("binder version");close(fd);return 2;}
    close(fd);
    if(v.protocol_version!=BINDER_CURRENT_PROTOCOL_VERSION || v.protocol_version!=8)return 3;
    printf("NU-BINDER-PROTOCOL %d\n",v.protocol_version);
    return 0;
}
int main(int argc,char **argv){
    if(argc==2 && !strcmp(argv[1],"binder"))return driver();
    if(argc==2 && !strcmp(argv[1],"pages")){printf("%d\n",getpagesize());return 0;}
    if(argc!=1)return 1;
    return run_embedded(sample,sizeof(sample));
}
