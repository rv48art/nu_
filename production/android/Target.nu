# Android release inspection. A positive result only admits a build to the lab.
# @input handset
push 0
jz wrong_product
# @input user_build
push 0
jz test_image
# @input current
push 0
jz patch
# @input locked_config
push 0
jz config
# @input files
push 0
jz catalogue
# @input signed_boot
push 0
jz verify
push "test-on-hardware"
print
halt
wrong_product:
push "wrong-device"
print
halt
test_image:
push "replace-test-build"
print
halt
patch:
push "update-patches"
print
halt
config:
push "check-security-settings"
print
halt
catalogue:
push "inspect-installed-apps"
print
halt
verify:
push "verify-signed-images"
print
halt
