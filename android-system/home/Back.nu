# System Back and the title bar use one navigation policy.
# Stop active listening before leaving its screen.
# @input listening
push 0
jz inspect_screen
push "cancelVoice"
print
halt
inspect_screen:
# @input home_screen
push 0
jz nested
# @input page_open
push 0
jz first_page
push "firstPage"
print
halt
first_page:
# @input is_launcher
push 1
jz separate_app
push "stayHome"
print
halt
separate_app:
push "background"
print
halt
nested:
push "up"
print
halt
