# nu_ OS for Android Emulator. This profile runs on the nu_ VM.
# @slot complete 50
# @input full
push 0
store @complete
push "nu_avd_x86_64"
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

load @complete
jz done
push "art.nu.oidar"
print
push "art.nu.guard"
print
push "art.nu.portal"
print
done:
halt
