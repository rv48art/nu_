# nu_ OS   /   operating system configuration generated before packaging
# @input target
push "sudo"
store 0
load 0
push "sudo"
text_equal
jz apt
push "Defaults env_reset,use_pty,!pwfeedback"
print
push "Defaults timestamp_type=tty,timestamp_timeout=2,passwd_tries=3"
print
push "Defaults umask=0077"
print
halt

apt:
load 0
push "apt"
text_equal
jz limits
push "Acquire::AllowInsecureRepositories \"false\";"
print
push "Acquire::AllowDowngradeToInsecureRepositories \"false\";"
print
push "APT::Get::AllowUnauthenticated \"false\";"
print
push "Acquire::Check-Valid-Until \"true\";"
print
push "Acquire::Check-Date \"true\";"
print
push "Acquire::https::Verify-Peer \"true\";"
print
push "Acquire::https::Verify-Host \"true\";"
print
push "APT::Update::Error-Mode \"any\";"
print
halt

limits:
load 0
push "limits"
text_equal
jz unknown
push "* soft core 0"
print
push "* hard core 0"
print
push "root soft core 0"
print
push "root hard core 0"
print
halt

unknown:
push "Unknown policy target"
print
halt
