# Assess the resources, checkout and selected product before building.
# @input workstation
push 0
jz linux
# @input memory
push 0
jz ram
# @input storage
push 0
jz disk
# @input checkout
push 0
jz sources
# @input layer
push 0
jz integrate
# @input product
push 0
jz choose
push "review-board"
print
halt
linux:
push "need-linux"
print
halt
ram:
push "need-ram"
print
halt
disk:
push "need-space"
print
halt
sources:
push "prepare-source"
print
halt
integrate:
push "install-layer"
print
halt
choose:
push "choose-product"
print
halt
