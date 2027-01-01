# nu_ OS for Android phones. Only the system adapter can open these fixed destinations.
push "section"
print
push "Settings"
print
push "Connections"
print
push ""
print
# @input cellular
push 1
jz after_dial
push "sim"
print
push "Apps"
print
push "Mobile network"
print
push "SIMs, data and roaming"
print

push "dial"
print
push "Mono"
print
push "Phone keypad"
print
push "Open the dialler with no number entered"
print
after_dial:
# @input wifi
push 1
jz after_wifi
push "wifi"
print
push "Switch"
print
push "Wi-Fi"
print
push "Find a network or manage saved networks"
print
after_wifi:
# @input bluetooth
push 1
jz after_bt
push "bt"
print
push "Switch"
print
push "Bluetooth"
print
push "Connect headphones and other devices"
print
after_bt:
push "vpn"
print
push "Shield"
print
push "VPN"
print
push "Review profiles and connection status"
print
push "section"
print
push "Shield"
print
push "Privacy & security"
print
push ""
print
push "permissions"
print
push "Shield"
print
push "Privacy"
print
push "Review app permissions and privacy controls"
print
push "security"
print
push "Shield"
print
push "Screen lock & security"
print
push "Open device security settings"
print
push "alert"
print
push "Apps"
print
push "Notifications"
print
push "Choose which apps can notify you"
print
push "section"
print
push "Settings"
print
push "Device"
print
push ""
print
push "battery"
print
push "Learn"
print
push "Battery"
print
push "Power use and charging information"
print
push "storage"
print
push "Apps"
print
push "Storage"
print
push "Review space used by apps and files"
print
push "display"
print
push "Sun"
print
push "Display"
print
push "Adjust brightness, text and screen timeout"
print
push "sound"
print
push "Mic"
print
push "Sound & vibration"
print
push "Control volume and tones"
print
push "access"
print
push "Settings"
print
push "Accessibility"
print
push "Reading, hearing and interaction tools"
print
push "system"
print
push "Info"
print
push "About this phone"
print
push "System version and hardware details"
print
halt
