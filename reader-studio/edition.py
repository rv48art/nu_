# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the five release pages from the four base guides and Reader Studio."""
import sys,runpy,argparse
from pathlib import Path
src=Path(__file__).resolve().parent
def home(original):
    anchor='<a href="nu_%20Files/Compare.html">'
    intro='Quick Read opens local files up to 8 MiB right here in your browser.'
    if original.count(anchor)!=1 or original.count(intro)!=1:raise ValueError("Check the release template")
    play='<a href="nu_%20Files/Reader%20Studio.html">'
    return original.replace(anchor,play+'Write a reader ↗</a>'+anchor).replace(intro,
        'Open files up to 8 MiB in Quick Read or '+play+'edit a nu_ reader</a> offline.')
def pages(root,out,manifest=None):
    if out.exists() or out.resolve()!=out or not out.parent.is_dir() or out.is_relative_to(root):
        raise ValueError('Choose a new folder outside the release. Provide its existing parent.')
    # The templates are shared with the base edition. Only the landing page gains links.
    reader=runpy.run_path(str(src/'build.py'))['build']()
    sys.path.insert(0,str(src.parent/'guides'))
    import build
    build.configure(root,out,manifest)
    import library,phone,welcome
    build.filespage()
    library.library()
    phone.page()
    welcome.page()
    with (out/'nu_ Files/Reader Studio.html').open('xb') as f:f.write(reader)
    p=out/'Start here.html'
    text=home(p.read_text('utf8'))
    p.write_text(text,'utf8',newline='\n')
    print("PASS five local pages built. Keep the structure alongside the other release assets.")
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('out',type=Path)
    a.add_argument('--root',type=Path,default=src.parents[1])
    options=a.parse_args()
    pages(options.root.resolve(strict=True),options.out.absolute())
