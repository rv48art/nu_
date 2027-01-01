# SPDX-License-Identifier: OFL-1.1
from pathlib import Path
import hashlib
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import RecordingPen
base=Path(__file__).resolve().parent
ops=[*range(29),*range(256,286)]
for stem,weight in [('NuRound-Regular',400),('NuRound-SemiBold',600),('NuRound-Bold',700),('NuMono-Regular',400)]:
    path=base/'fonts'/(stem+'.ttf')
    f=TTFont(path,checkChecksums=2)
    mono=stem.startswith('NuMono')
    cmap=f.getBestCmap()
    assert f['name'].getDebugName(16)==('nu_ Mono' if mono else 'nu_ Round')
    assert f['OS/2'].usWeightClass==weight
    assert len(ops)==59
    for cp in [*range(32,127),*(0xe000+i for i in ops)]:
        assert cp in cmap
        name=cmap[cp]
        g=f['glyf'][name]
        if cp!=32:assert g.numberOfContours>0
        if mono:assert f['hmtx'][name][0]==600,(name,cp)
    def outline(cp):
        pen=RecordingPen()
        f.getGlyphSet()[cmap[cp]].draw(pen)
        return str(pen.value)
    assert len({outline(0xe000+i) for i in ops})==59
    assert len({outline(ord(s)) for s in 'Il10O|'})==6
    assert 'qCurveTo' in outline(95)
    print(path.name,'PASS',len(cmap),'mapped characters, 59 distinct instructions, SHA256',hashlib.sha256(path.read_bytes()).hexdigest())
