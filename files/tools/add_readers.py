"""Verify the offline Windows inputs, then install only the required modules."""
from pathlib import Path, PurePosixPath
import hashlib,os,zipfile,sys,shutil

LOCK={
    "pypdfium2-5.16.1-py3-none-win_amd64.whl":(
        "https://files.pythonhosted.org/packages/27/50/73023b28115d518e2e6a5b8f55e597bc6f64302bedc0fb80abb90fbe2e1c/pypdfium2-5.16.1-py3-none-win_amd64.whl",
        4294249,"90e3484ee3eec10daddf2d1509e7d7bd06e845437b76941e870720633df13391"),
    "imageio_ffmpeg-0.8.1-py3-none-win_amd64.whl":(
        "https://files.pythonhosted.org/packages/82/0c/a1d49f3dd2688bd750b4986f8e271ad11f8e729a896070ea25f587b44da8/imageio_ffmpeg-0.8.1-py3-none-win_amd64.whl",
        38893483,"f27ca4cb85e2d4946deedbce1a81245dfd942a2bcf94b53676fb3956aa95bf1b")
}
def add(folder,kit):
    if not (kit/'runtime/python314._pth').is_file():raise ValueError("use the pinned private Python runtime")
    for filename,(url,length,digest) in LOCK.items():
        p=folder/filename
        if p.stat().st_size!=length or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise ValueError(filename)
        with zipfile.ZipFile(p) as z:
            for n in z.namelist():
                parts=PurePosixPath(n).parts
                if n.startswith(("/", "\\")) or ":" in n or "\\" in n or any(v in (".","..") for v in parts):raise ValueError("archive path")
                if n.endswith("/"):continue
                if n.startswith("imageio_ffmpeg/"):
                    if not n.endswith("v9.0.2.exe"):continue
                    target=kit/"media/ffmpeg.exe"
                elif n.startswith(("pypdfium2/","pypdfium2_raw/","pypdfium2_cfg/")) or parts[0].endswith(".dist-info"):
                    target=kit/"runtime"/n
                else:continue
                target.parent.mkdir(exist_ok=True,parents=True)
                if target.resolve()!=target.absolute():raise ValueError("link")
                data=z.read(n)
                if target.exists():
                    if target.read_bytes()!=data:raise ValueError("modified copy")
                else:
                    with target.open("xb") as f:f.write(data)
    if hashlib.sha256((kit/"media/ffmpeg.exe").read_bytes()).hexdigest()!="3256173f3f8bffd7df12227c68adf68025edb1832273a9530688a7bb1ed8edec":
        raise ValueError("FFmpeg digest differs")
    print("Verified Windows PDF and media libraries")

if __name__=="__main__":
    add(*[Path(a).resolve() for a in sys.argv[1:]])
