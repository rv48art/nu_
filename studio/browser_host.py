# SPDX-License-Identifier: GPL-3.0-or-later
"""Launch a separate Firefox ESR installation, without switching the default browser."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
SEED=ROOT/'Browser'
POLICY=Path('distribution/policies.json')
BASE='153.9.0'
FILES=('firefox.exe','xul.dll','updater.exe')

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def verify_seed(folder):
    expected=json.loads((folder/'manifest.json').read_text('utf8'))
    tree=folder/'core'
    if set(expected)!={p.relative_to(tree).as_posix() for p in tree.rglob('*') if p.is_file()}:
        raise OSError('Incomplete Firefox runtime')
    for name in expected:
        path=tree/name
        if path!=path.resolve() or tree not in path.parents or digest(path)!=expected[name]:
            raise OSError('Firefox seed verification failed')
    if not all(name in expected for name in (*FILES,POLICY.as_posix())):
        raise OSError('Missing required browser files')


def validate(runtime):
    if any((runtime/name).resolve()!=runtime/name for name in FILES):
        raise OSError('Browser link refused')
    system=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    env=dict(os.environ,NU_FIREFOX_PATH=str(runtime),PSModulePath=str(system.parent/'Modules'))
    check="""$ErrorActionPreference='Stop'
    $env:PSModulePath=Join-Path $PSHOME 'Modules'
    foreach ($f in @('firefox.exe','updater.exe','xul.dll')){
      $sig=Get-AuthenticodeSignature -LiteralPath (Join-Path $env:NU_FIREFOX_PATH $f)
      if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch '^CN=Mozilla Corporation,'){exit 2}
    }
    $v=(Get-Item -LiteralPath (Join-Path $env:NU_FIREFOX_PATH 'firefox.exe')).VersionInfo.ProductVersion
    if([version]($v -replace '[^0-9.].*$','') -lt [version]'153.9.0'){exit 3}
    """
    try:
        job=subprocess.run([system,'-NoLogo','-NoProfile','-NonInteractive','-Command',check],
                           env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           timeout=40,creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired as e:
        raise OSError('Browser verification timed out') from e
    if job.returncode:raise OSError('Mozilla publisher or version could not be verified')


def prepare(base,seed=SEED):
    """Keep automatic upstream updates writable and user data out of the signed kit."""
    base=Path(base).absolute()
    base.mkdir(exist_ok=True,parents=True)
    if base.resolve()!=base:raise OSError('Use an unlinked, local folder')
    install=base/('Firefox-'+BASE)
    if not install.exists():
        verify_seed(seed)
        with tempfile.TemporaryDirectory(dir=base,prefix='install-') as tmp:
            here=Path(tmp)/'core'
            shutil.copytree(seed/'core',here)
            verify_seed_copy=json.loads((seed/'manifest.json').read_text('utf8'))
            if not all(digest(here/name)==value for name,value in verify_seed_copy.items()):
                raise OSError('Browser installation was incomplete')
            validate(here)
            try:here.rename(install)
            except FileExistsError:pass
    if install!=install.resolve():raise OSError('Browser link refused')
    validate(install)
    rules=install/POLICY
    if rules.resolve()!=rules or digest(rules)!=digest(seed/'core'/POLICY):
        raise OSError('Browser protection settings changed')
    profile=base/'Profile'
    profile.mkdir(exist_ok=True)
    if profile.resolve()!=profile:raise OSError('Profile link refused')
    return install/'firefox.exe',profile


def creator_url(mode):
    if mode not in ('draw','game','app','site','code'):raise ValueError('Unknown workspace')
    page=ROOT/'studio/Create/index.html'
    if page.resolve()!=page or not page.is_file():raise OSError('Missing the creator app')
    return page.as_uri()+'#'+mode


def launch(mode=None):
    url=creator_url(mode) if mode is not None else 'about:blank'
    if sys.platform=='win32':
        app,profile=prepare(Path(os.environ['LOCALAPPDATA'])/'nu_OS/Browser')
        argv=[app,'-profile',profile,'-new-window',url]
    else:
        app=Path('/usr/bin/firefox-esr')
        argv=[app,'--new-window',url]
    return subprocess.Popen(argv,cwd=app.parent,
                            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
