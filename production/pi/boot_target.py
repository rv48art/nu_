"""Bind the current, verified read-only backing card to a single QEMU test process."""
import os,sys,re
from pathlib import Path
import arm_lab as lab
from arm_lab import check,vm,home
active='pi-guard5'
current=None
qimg='b103d2168160bb9acedb681d8ff958628f28d4f803b2a9a133c1228ae41f6774'

def identity(f):
    check(f.resolve()==f and f.is_file()and f.is_relative_to(home/'out') and f.drive=='D:'and
          f.stat().st_nlink==1 and f.stat().st_size==10116661248,'RC4 card identity')
    s=f.stat()
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns

def bind(name,pin):
    global current
    check(sys.platform=='win32' and __debug__ and current is None and
          re.fullmatch('card-[1-9][0-9]?',name) and re.fullmatch('[a-f0-9]{64}',pin),'Local Pi test')
    disk,receipt=lab.checked(name,pin)
    check(lab.machine.w==home and lab.machine.bin==vm.legacy/'tools/qemu','Virtual test paths')
    lab.valid(lab.machine.bin/'qemu-img.exe',qimg)
    data=receipt['profile']
    check(data['version']['version']=='2.1~rc4-1' and data['daily']['version']==28226 and
          data['engine_manifest']=='20e26160c63f2c7fbd7c29557a037ba1e8f5e521135070249064c2abda881a90' and
          not data['hardware_tested'] and data['software_profile']=='nu-pi-rc4-1','Approved RC4 card')
    current=(disk,identity(disk),receipt)
    return disk,receipt

def image(profile):
    check(profile==active and current is not None,'Only this process may use its own test image')
    valid(current[0])
    return current[0]

def profile_data():
    valid(image(active))
    return current[2]['profile']

def valid(disk):
    check(current is not None and disk==current[0] and identity(disk)==current[1],'Original card file has changed')

def unchanged():
    disk=image(active)
    lab.valid(disk,current[2]['img_sha256'],current[2]['img_bytes'])
    valid(disk)
    return current[2]['img_sha256']
