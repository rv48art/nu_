"""Render the flat desktop backgrounds, boot screens and installer artwork."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication,QPainter,QColor,QFont,QFontInfo,QPixmap,QImage

app=QGuiApplication([])
font=QFont('nu_ Mono')
if QFontInfo(font).family()!='nu_ Mono':
    raise ValueError('Qt did not select the installed nu_ Mono font')
app.setFont(font)
black=QPixmap(1600,900)
black.fill(Qt.GlobalColor.black)
white=QPixmap(1600,900)
white.fill(Qt.GlobalColor.white)
BG=Path('/usr/share/backgrounds')
BG.mkdir(exist_ok=True)
def write(pix,path):
    assert pix.save(str(path)), path

def text(p, x,y,title,size,weight=600,col='#FFFFFF'):
    f=QFont('nu_ Mono')
    f.setPixelSize(size)
    f.setWeight(QFont.Weight(weight))
    p.setFont(f)
    p.setPen(QColor(col))
    p.drawText(x,y,title)

def start(w,h,background=True):
    pix=QPixmap(w,h)
    pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    if background:
        p.drawPixmap(0,0,w,h,black)
    return pix,p

write(black,BG/'nu-black.png')
write(white,BG/'nu-white.png')
login,p=start(1600,900)
text(p,253,161,'nu_ OS',55,800)
text(p,257,762,'2.0 RC4    /    LINUX x86_64',17,500,'#CCCCCC')
p.end()
write(login,BG/'nu-login.png')
for name,w,h in [('grub',1280,720),('bios',640,480)]:
    pix,p=start(w,h)
    if name=='grub':
        text(p,94,189,'nu_ OS',92,800)
        text(p,98,231,'2.0 RC4    /    LINUX x86_64',18,500,'#CCCCCC')
    else:
        text(p,52,105,'nu_ OS',55,800)
        text(p,54,132,'2.0 RC4    /    LINUX x86_64',12,500,'#CCCCCC')
    p.end()
    write(pix.toImage().convertToFormat(QImage.Format.Format_RGB888),BG/('nu-'+name+'.png'))
selected=QPixmap(8,8)
selected.fill(QColor('#393939'))
write(selected,BG/'selected_c.png')
mark,p=start(268,102,False)
f=QFont('nu_ Mono')
f.setWeight(QFont.Weight.ExtraBold)
f.setPixelSize(62)
p.setFont(f)
p.setPen(QColor('white'))
p.drawText(mark.rect(),Qt.AlignmentFlag.AlignCenter,'nu_ OS')
p.end()
write(mark,'/usr/share/plymouth/themes/nu/watermark.png')
installer=Path('/etc/calamares/branding/debian')
brand,p=start(620,520)
text(p,45,92,'nu_ OS',57,800)
text(p,47,135,'2.0 RC4    /    LINUX',14,500,'#DDDDDD')
p.end()
write(brand,installer/'welcome.png')
write(black,installer/'slide1.png')
write(QPixmap('/usr/share/icons/hicolor/scalable/apps/nu-os.svg'),installer/'debian-logo.png')
