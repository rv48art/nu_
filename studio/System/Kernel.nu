# nu_ OS   /   kernel settings for local users and network interfaces
push "# Local information disclosure and memory protection"
print
push "kernel.dmesg_restrict = 1"
print
push "kernel.kptr_restrict = 2"
print
push "kernel.randomize_va_space = 2"
print
push "kernel.yama.ptrace_scope = 1"
print
push "kernel.unprivileged_bpf_disabled = 2"
print
push "kernel.perf_event_paranoid = 3"
print
push "fs.protected_hardlinks = 1"
print
push "fs.protected_symlinks = 1"
print
push "fs.protected_fifos = 2"
print
push "fs.protected_regular = 2"
print
push "fs.suid_dumpable = 0"
print

push "net.ipv4.conf."
push "accept_redirects"
call setting
push "net.ipv4.conf."
push "send_redirects"
call setting
push "net.ipv4.conf."
push "accept_source_route"
call setting
push "net.ipv6.conf."
push "accept_redirects"
call setting
push "net.ipv6.conf."
push "accept_source_route"
call setting
push "net.ipv4.tcp_syncookies = 1"
print
push "kernel.sysrq = 0"
print
push "kernel.kexec_load_disabled = 1"
print
push "net.core.bpf_jit_harden = 2"
print
push "net.ipv4.conf.all.rp_filter = 2"
print
push "net.ipv4.conf.default.rp_filter = 2"
print
push "net.ipv4.tcp_rfc1337 = 1"
print
push "net.ipv4.ip_forward = 0"
print
push "net.ipv6.conf.all.forwarding = 0"
print
halt

setting:
store 1
store 0
load 0
push "all."
add
load 1
add
push " = 0"
add
print
load 0
push "default."
add
load 1
add
push " = 0"
add
print
ret
