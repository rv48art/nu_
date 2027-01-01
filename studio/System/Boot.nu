# nu_ OS   /   shared boot entries for GRUB and ISOLINUX
# @input loader
push "grub"
store 0
load 0
push "grub"
text_equal
load 0
push "bios"
text_equal
add
jz invalid

load 0
push "live"
push "l"
push "Try or install nu_ OS"
push "quiet splash"
call entry
load 0
push "verify"
push "v"
push "Check the installation media"
push "verify-checksums"
call entry
load 0
push "basic"
push "g"
push "Basic graphics"
push "nomodeset"
call entry
load 0
push "grub"
text_equal
jz done
push "menuentry \"Restart the computer\" {"
print
push "    reboot"
print
push "}"
print
push "menuentry \"Power off\" {"
print
push "    halt"
print
push "}"
print
done:
halt

invalid:
push "Unknown bootloader"
print
halt

entry:
store 4
store 3
store 2
store 1
store 0
push "boot=live components username=nu hostname=nu-live apparmor=1 security=apparmor init_on_alloc=1 init_on_free=1 slab_nomerge page_alloc.shuffle=1 randomize_kstack_offset=on "
load 4
add
store 4
load 0
push "grub"
text_equal
jz bios
push "menuentry \""
load 3
add
push "\" --hotkey="
add
load 2
add
push " {"
add
print
push "    unset theme"
print
push "    clear"
print
push "    echo \"  Starting nu_ OS...\""
print
push "    linux /live/vmlinuz "
load 4
add
push " findiso=${iso_path}"
add
print
push "    initrd /live/initrd.img"
print
push "}"
print
ret

bios:
push "label "
load 1
add
print
push "    menu label ^"
load 3
add
print
load 1
push "live"
text_equal
jz options
push "    menu default"
print
options:
push "    linux /live/vmlinuz"
print
push "    initrd /live/initrd.img"
print
push "    append "
load 4
add
print
ret
