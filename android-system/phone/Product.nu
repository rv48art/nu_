# nu_ OS / ARM64 Android phone release
# Public core. Set full to 1 to request optional nu_ components.
# @slot library 50
# @input full
push 0
store @library
push "nu_phone_arm64"
print
push "nu_"
print
push "nu_ OS"
print
push "art.nu.home/.Home"
print
push "art.nu.home"
print
push "art.nu.files"
print
push "art.nu.create"
print

load @library
jz done
push "art.nu.oidar"
print
push "art.nu.guard"
print
push "art.nu.portal"
print
done:
halt
