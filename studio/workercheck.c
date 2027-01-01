/* Read-only check of the actual worker environment. Never connects to a peer. */
#include <errno.h>
#include <stdio.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/statvfs.h>
#include <unistd.h>
#include <linux/seccomp.h>

static int bound(int resource, rlim_t maximum) {
    struct rlimit limits;
    return getrlimit(resource, &limits) == 0 && limits.rlim_max <= maximum;
}

int main(void) {
    struct statvfs view;
    if (prctl(PR_GET_NO_NEW_PRIVS,0,0,0,0) != 1 ||
        prctl(PR_GET_SECCOMP,0,0,0,0) != SECCOMP_MODE_FILTER) return 10;
    if (statvfs("/", &view) || !(view.f_flag & ST_RDONLY)) return 11;
    const char *hidden[] = {"/usr","/home","/proc","/etc","/sys","/root","/bin","/var","/run",NULL};
    for (int i=0; hidden[i]; ++i) {
        if (access(hidden[i],F_OK) == 0 || errno != ENOENT) return 12;
    }
    if (!bound(RLIMIT_CPU,5) || !bound(RLIMIT_AS,268435456) ||
        !bound(RLIMIT_CORE,0) || !bound(RLIMIT_NOFILE,64) ||
        !bound(RLIMIT_FSIZE,4194304)) return 13;
    if (socket(AF_INET, SOCK_STREAM, 0) != -1 || errno != EPERM) return 14;
    if (socket(AF_UNIX, SOCK_STREAM, 0) != -1 || errno != EPERM) return 15;
    if (access("/program",R_OK) || statvfs("/program",&view) || !(view.f_flag & ST_RDONLY)) return 16;
    puts("ISOLATED");
    return 0;
}
