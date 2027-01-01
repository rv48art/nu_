# nu_ Guard / factory application files
# 0 is the main APK, 1 references resources installed by Android,
# 2 references the manufacturer build's presigned application set.
# @input split
push 0
jz main
# @input app_set
push 0
jz resource
push 2
print
halt
resource:
push 1
print
halt
main:
push 0
print
halt
